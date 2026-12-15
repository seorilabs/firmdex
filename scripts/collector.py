"""Single-writer, offline collection of normalized annual filings and public NPS rows."""

import argparse
import calendar
import fcntl
import hashlib
import json
import re
import shutil
import sqlite3
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def windows(last_year):
    for year in range(last_year - 4, last_year + 1):
        for month in range(1, 13):
            yield (
                date(year, month, 1),
                date(year, month, calendar.monthrange(year, month)[1]),
            )


def sample():
    data = Path(__file__).resolve().parents[1] / "src/reports.json"
    return [
        dict(
            r,
            year=2025,
            scope="consolidated",
            unit="KRW_million",
            salaryBasis="total",
            report="11011",
        )
        for r in json.loads(data.read_text())
    ]


class Stop(Exception):
    def __init__(self, reason):
        super().__init__(
            reason if reason in ("auth", "ip", "quota", "temporary") else "unknown"
        )


def request(fn, sleep):
    for attempt in range(4):
        try:
            return fn()
        except (TimeoutError, ConnectionError):
            if attempt == 3:
                raise Stop("temporary") from None
            sleep(2**attempt)


def check(condition):
    if not condition:
        raise ValueError("invalid collection data")


def header(row):
    check(
        re.fullmatch("[0-9]{8}", row["id"])
        and re.fullmatch("[0-9]{14}", row["receipt"])
    )
    check(
        type(row["year"]) is int
        and 1900 <= row["year"] <= 2100
        and row["report"] == "11011"
    )
    previous = row.get("previous")
    withdrawn = row.get("withdrawn", False)
    check(type(withdrawn) is bool and (not withdrawn or previous))
    if previous is not None:
        check(re.fullmatch("[0-9]{14}", previous) and previous < row["receipt"])
    return {
        key: row[key]
        for key in ("id", "receipt", "report", "year", "previous", "withdrawn")
        if key in row
    }


def filing(meta, row):
    check(header(row) == meta)
    if meta.get("withdrawn"):
        return meta
    check(row["unit"] == "KRW_million" and row["scope"] in ("consolidated", "separate"))
    check(
        row["salaryBasis"] == "total"
        and re.fullmatch(
            r"[0-9]{1,3}(?:[.][0-9]+|년(?: [0-9]{1,2}개월)?)?", row["years"]
        )
    )
    for key in ("employees", "sales", "profit", "salary"):
        check(type(row[key]) is int and (key == "profit" or row[key] >= 0))
    return meta | {
        k: row[k]
        for k in ("unit", "scope", "years", "employees", "sales", "profit", "salary")
    }


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.parts = self.root / "parts"

    def __enter__(self):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = (self.root / ".lock").open("a")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.db = sqlite3.connect(self.root / "index.sqlite")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS months(month TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS cursor(day TEXT PRIMARY KEY, error TEXT);
                CREATE TABLE IF NOT EXISTS queue(receipt TEXT PRIMARY KEY, meta TEXT, state TEXT, retry TEXT);
                CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, sha TEXT);
                CREATE TABLE IF NOT EXISTS versions(source TEXT, entity TEXT, period TEXT,
                    revision TEXT, path TEXT, withdrawn INTEGER, input_hash TEXT,
                    PRIMARY KEY(source,entity,period,revision));
            """)
            import duckdb

            self.engine = duckdb.connect(config={"threads": 2})
            self.parts.mkdir(exist_ok=True)
            known = {p for (p,) in self.db.execute("SELECT path FROM files")}
            for p in self.parts.iterdir():
                if (
                    re.fullmatch(
                        r"(dart|nps)-[0-9]{4}(-[0-9]{2})?-[a-f0-9]{64}\.(partial|parquet)",
                        p.name,
                    )
                    and p.name not in known
                ):
                    p.unlink()
            return self
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *args):
        for key in ("engine", "db", "lock"):
            if obj := getattr(self, key, None):
                obj.close()

    def start(self, today):
        (last,) = self.db.execute(
            "SELECT max(day) FROM cursor WHERE day != ''"
        ).fetchone()
        return (
            min(today - timedelta(days=6), date.fromisoformat(last) - timedelta(days=7))
            if last
            else today - timedelta(days=6)
        )

    def count(self, state):
        return self.db.execute(
            "SELECT count(*) FROM queue WHERE state=?", (state,)
        ).fetchone()[0]

    def enqueue(self, items):
        for item in items:
            meta = header(item)
            self.db.execute(
                "INSERT OR IGNORE INTO queue VALUES (?,?,'pending',NULL)",
                (meta["receipt"], encode(meta)),
            )
            (stored,) = self.db.execute(
                "SELECT meta FROM queue WHERE receipt=?", (meta["receipt"],)
            ).fetchone()
            check(encode(meta) == stored)

    def backfill(self, last_year, discover, sleep=time.sleep):
        """Queue one complete month per transaction. Drain with collect()."""
        for start, end in windows(last_year):
            if self.db.execute(
                "SELECT 1 FROM months WHERE month=?", (start.isoformat(),)
            ).fetchone():
                continue
            items = request(
                lambda start=start, end=end: list(discover(start, end)), sleep
            )
            with self.db:
                self.enqueue(items)
                self.db.execute("INSERT INTO months VALUES (?)", (start.isoformat(),))

    def collect(self, today, discover, fetch, sleep=time.sleep):
        try:
            start = self.start(today)
            items = request(lambda: list(discover(start, today)), sleep)
            with self.db:
                self.enqueue(items)
                self.db.execute(
                    "INSERT OR REPLACE INTO cursor VALUES (?,NULL)",
                    (today.isoformat(),),
                )
            pending = self.db.execute(
                """SELECT receipt,meta FROM queue WHERE state='pending'
                AND (retry IS NULL OR retry<=?) ORDER BY receipt""",
                (today.isoformat(),),
            ).fetchall()
            groups = {}

            def flush():
                for year, rows in groups.items():
                    self.write("dart", year, rows)
                groups.clear()

            for pos, (receipt, raw) in enumerate(pending):
                if pos and pos % 500 == 0:
                    flush()
                meta = json.loads(raw)
                try:
                    row = filing(meta, request(lambda meta=meta: fetch(meta), sleep))
                except Stop as err:
                    if str(err) != "temporary":
                        flush()
                        raise
                    with self.db:
                        self.db.execute(
                            "UPDATE queue SET retry=? WHERE receipt=?",
                            ((today + timedelta(days=1)).isoformat(), receipt),
                        )
                except (KeyError, ValueError, TypeError):
                    with self.db:
                        self.db.execute(
                            "UPDATE queue SET state='invalid' WHERE receipt=?",
                            (receipt,),
                        )
                else:
                    groups.setdefault(str(row["year"]), []).append(row)
            flush()
        except Stop as err:
            with self.db:
                self.db.execute(
                    "INSERT OR REPLACE INTO cursor VALUES ('',?)", (str(err),)
                )
            raise

    def pension(self, month, file_id, rows):
        check(
            re.fullmatch("[0-9]{4}-(0[1-9]|1[0-2])", month)
            and rows
            and re.fullmatch("[A-Za-z0-9_-]+", file_id)
        )
        seen = set()
        for r in rows:
            check(
                set(r) == {"id", "n", "salary"}
                and re.fullmatch("[a-f0-9]{24}", r["id"])
            )
            check(r["id"] not in seen and type(r["n"]) is int and r["n"] >= 10)
            check(r["salary"] is None or type(r["salary"]) is int and r["salary"] >= 0)
            seen.add(r["id"])
        return self.write("nps", month, rows, file_id)

    def write(self, source, period, rows, file_id=None):
        raw = encode(rows)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        if (
            file_id
            and self.db.execute(
                """SELECT 1 FROM versions WHERE source='nps'
                AND entity=? AND period=? AND input_hash=?""",
                (file_id, period, digest),
            ).fetchone()
        ):
            return False
        name = f"{source}-{period}-{digest}"
        temp = self.parts / (name + ".partial")
        final = self.parts / (name + ".parquet")
        # Store a typed table, never the transport envelope or arbitrary response fields.
        self.engine.execute(
            "CREATE OR REPLACE TEMP TABLE batch AS SELECT unnest(from_json(?,json_structure(?)), recursive:=true)",
            [raw, raw],
        )
        self.engine.table("batch").write_parquet(str(temp), compression="zstd")
        check(
            self.engine.read_parquet(str(temp)).count("*").fetchall()[0][0] == len(rows)
        )
        temp.replace(final)
        self.commit_files(final, source, period, rows, digest, file_id)
        return True

    def commit_files(self, final, source, period, rows, digest, file_id):
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO files VALUES (?,?)",
                (final.name, checksum(final)),
            )
            if file_id:
                rev = self.db.execute(
                    "SELECT count(*) FROM versions WHERE source='nps'"
                ).fetchone()[0]
                entries = [(source, file_id, period, str(rev), final.name, 0, digest)]
            else:
                entries = [
                    (
                        source,
                        r["id"],
                        period,
                        r["receipt"],
                        final.name,
                        r.get("withdrawn", False),
                        digest,
                    )
                    for r in rows
                ]
                self.db.executemany(
                    "UPDATE queue SET state='done' WHERE receipt=?",
                    [(r["receipt"],) for r in rows],
                )
                if rows and "payroll" in rows[0]:
                    self.db.executemany(
                        "UPDATE annual SET state='done',result=? WHERE receipt=?",
                        [(encode(r), r["receipt"]) for r in rows],
                    )
            self.db.executemany("INSERT INTO versions VALUES (?,?,?,?,?,?,?)", entries)

    def public(self):
        result = []
        latest = self.db.execute("""SELECT source,period,revision,path FROM (
            SELECT *, row_number() OVER (PARTITION BY source,period,
                CASE WHEN source='dart' THEN entity END ORDER BY CAST(revision AS INTEGER) DESC) AS pos
            FROM versions) WHERE pos=1 AND withdrawn=0 ORDER BY path,revision""")
        groups = {}
        for source, period, revision, path in latest:
            groups.setdefault((source, period, path), set()).add(revision)
        for (source, period, path), revisions in groups.items():
            data = self.engine.read_parquet(str(self.parts / path))
            for values in data.fetchall():
                row = dict(zip(data.columns, values))
                if source == "nps" or row["receipt"] in revisions:
                    result.append(
                        dict(
                            {
                                k: v
                                for k, v in row.items()
                                if v is not None or k == "salary"
                            },
                            source=source,
                            period=period,
                        )
                    )
        return sorted(result, key=lambda r: (r["source"], r["period"], r["id"]))

    def digest(self):
        return hashlib.sha256(encode(self.public()).encode()).hexdigest()

    def snapshot(self, dest):
        dest = Path(dest)
        dest.mkdir(mode=0o700)
        (dest / "parts").mkdir()
        dbfile = dest / "index.sqlite"
        db = sqlite3.connect(dbfile)
        try:
            self.db.backup(db)
            for name, sha in db.execute("SELECT path,sha FROM files"):
                target = dest / "parts" / name
                shutil.copyfile(self.parts / name, target)
                check(checksum(target) == sha)
        finally:
            db.close()
        (dest / "complete").write_text(checksum(dbfile))

    @staticmethod
    def restore(src, dest):
        src, dest = Path(src), Path(dest)
        check(
            not dest.exists()
            and checksum(src / "index.sqlite") == (src / "complete").read_text()
        )
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            root = Path(tmp) / "restore"
            root.mkdir(mode=0o700)
            (root / "parts").mkdir()
            shutil.copyfile(src / "index.sqlite", root / "index.sqlite")
            db = sqlite3.connect(root / "index.sqlite")
            try:
                check(db.execute("PRAGMA integrity_check").fetchone() == ("ok",))
                for name, sha in db.execute("SELECT path,sha FROM files"):
                    check(Path(name).name == name)
                    target = root / "parts" / name
                    shutil.copyfile(src / "parts" / name, target)
                    check(checksum(target) == sha)
            finally:
                db.close()
            root.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path, help="new private demo directory")
    args = parser.parse_args()
    args.directory.mkdir(mode=0o700)
    reports = {r["receipt"]: r for r in sample()}
    with Store(args.directory / "store") as store:
        for _ in range(2):
            store.collect(
                date.today(),
                lambda a, b: reports.values(),
                lambda r: reports[r["receipt"]],
            )
        before = store.digest()
        store.snapshot(args.directory / "backup")
    Store.restore(args.directory / "backup", args.directory / "restored")
    with Store(args.directory / "restored") as restored:
        check(before == restored.digest() and restored.count("done") == len(reports))
        print("restored", restored.count("done"), before)
