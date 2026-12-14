"""Private, versioned data.go.kr partitions. Only counts leave this module."""

import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from collector import Store, check, checksum, encode
from rules import estimate, public_name


def digits(value, width):
    value = str(value or "").strip()
    return value if re.fullmatch(f"[0-9]{{{width}}}", value) and int(value) else ""


def day(value):
    value = digits(value, 8)
    check(value and date.fromisoformat(value))
    return value


def normalize(source, raw):
    crno = digits(raw.get("crno"), 13)
    check(crno)
    if source == "outline":
        check(raw.get("corpNm"))
        start, end = day(raw.get("fstOpegDt")), day(raw.get("lastOpegDt"))
        check(start <= end)
        return {
            "crno": crno,
            "name": raw["corpNm"],
            "start": start,
            "end": end,
            "bzno": digits(raw.get("bzno"), 10),
            "dart": digits(raw.get("fssCorpUnqNo"), 8),
            "industry": raw.get("sicNm") or "",
            "founded": digits(raw.get("enpEstbDt"), 8),
            "employees": str(raw.get("enpEmpeCnt") or ""),
            "salary_krw": str(raw.get("enpPn1AvgSlryAmt") or ""),
        }
    base = {"crno": crno, "asof": day(raw.get("basDt"))}
    if source == "affiliate":
        child = digits(raw.get("afilCmpyCrno"), 13)
        check(child or raw.get("afilCmpyNm"))
        return dict(base, child=child, name=raw.get("afilCmpyNm") or "")
    check(source == "subsidiary" and raw.get("sbrdEnpNm"))
    return dict(
        base, name=raw["sbrdEnpNm"], founded=digits(raw.get("sbrdEnpEstbDt"), 8)
    )


def project(source, row, sample_only):
    try:
        return normalize(source, row)
    except (ValueError, TypeError, KeyError):
        if not sample_only:
            raise
        # Keep a countable placeholder in the private sample, never the raw row.
        return {"rejected": True}


def links(rows):
    """Only link an unambiguous newest record. Never fall back to a name."""
    newest = {}
    conflicts = {}
    for row in rows:
        key = row["crno"]
        old = newest.get(key)
        if old is None or old["end"] < row["end"]:
            newest[key] = row
            conflicts.pop(key, None)
        elif old["end"] == row["end"] and old != row:
            conflicts.setdefault(key, []).append(row)
    biz = Counter(r["bzno"] for r in newest.values())
    dart = Counter(r["dart"] for r in newest.values())
    for alternatives in conflicts.values():
        biz.update(row["bzno"] for row in alternatives)
        dart.update(row["dart"] for row in alternatives)
    return [
        r
        for k, r in newest.items()
        if k not in conflicts
        and r["bzno"]
        and r["dart"]
        and biz[r["bzno"]] == dart[r["dart"]] == 1
    ]


def status_rows(ids, data, asof):
    check(0 < len(ids) <= 100 and len(set(ids)) == len(ids))
    check(Counter(ids) == Counter(r.get("b_no") for r in data))
    result = {}
    for row in data:
        code = row.get("b_stt_cd") or ""
        number = digits(row["b_no"], 10)
        check(number and code in ("01", "02", "03", ""))
        result[number] = {
            "bzno": number,
            "status": code or "unknown",
            "asof": day(asof),
            "closed": day(row["end_dt"]) if row.get("end_dt") else "",
        }
    return [result[i] for i in ids]


class CompanyStore(Store):
    def __enter__(self):
        super().__enter__()
        known = {path for (path,) in self.db.execute("SELECT path FROM files")}
        for path in self.parts.iterdir():
            if (
                re.fullmatch(
                    r"(outline|affiliate|subsidiary|status)-[a-f0-9]{64}\.(partial|parquet)",
                    path.name,
                )
                and path.name not in known
            ):
                path.unlink()
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS batches(
            id INTEGER PRIMARY KEY,source TEXT,run TEXT,sample INTEGER,size INTEGER,done INTEGER DEFAULT 0,
            UNIQUE(source,run,sample));
          CREATE TABLE IF NOT EXISTS pages(
            batch INTEGER,num INTEGER,total INTEGER,path TEXT,
            PRIMARY KEY(batch,num), UNIQUE(batch,path));
        """)
        return self

    def sync(
        self,
        source,
        run,
        fetch,
        *,
        size=1000,
        limit=None,
        sample_only=False,
        transform=None,
    ):
        """fetch(page) returns total and rows. Resume only after rechecking the boundary."""
        check(source in ("outline", "affiliate", "subsidiary", "status") and size > 0)
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO batches(source,run,sample,size) VALUES (?,?,?,?)",
                (source, run, sample_only, size),
            )
        batch, done, original_size = self.db.execute(
            "SELECT id,done,size FROM batches WHERE source=? AND run=? AND sample=?",
            (source, run, sample_only),
        ).fetchone()
        check(size == original_size)
        if done:
            return True

        def read(num):
            total, raw = fetch(num)
            check(total > 0 and len(raw) == min(size, total - (num - 1) * size) and raw)
            rows = (
                raw
                if source == "status"
                else [
                    transform(source, r)
                    if transform
                    else project(source, r, sample_only)
                    for r in raw
                ]
            )
            check(any(not r.get("rejected") for r in rows))
            check(
                source != "status"
                or all(set(r) == {"bzno", "status", "asof", "closed"} for r in rows)
            )
            payload = encode(sorted(rows, key=encode))
            digest = hashlib.sha256(payload.encode()).hexdigest()
            return total, payload, f"{source}-{digest}.parquet"

        prev = self.db.execute(
            "SELECT num,total,path FROM pages WHERE batch=? ORDER BY num DESC LIMIT 1",
            (batch,),
        ).fetchone()
        num, total = 1, None
        try:
            if prev:
                n, count, name = prev
                current, _, path = read(n)
                if (current, path) == (count, name):
                    num, total = n + 1, count
                else:
                    with self.db:
                        self.db.execute("DELETE FROM pages WHERE batch=?", (batch,))
            while limit is None or num <= limit:
                count, payload, name = read(num)
                check(total is None or total == count)
                total = count
                check(
                    not self.db.execute(
                        "SELECT 1 FROM pages WHERE batch=? AND path=?", (batch, name)
                    ).fetchone()
                )
                final = self.parts / name
                existing = self.db.execute(
                    "SELECT sha FROM files WHERE path=?", (name,)
                ).fetchone()
                if existing:
                    check(checksum(final) == existing[0])
                else:
                    temp = final.with_suffix(".partial")
                    self.engine.execute(
                        "CREATE OR REPLACE TEMP TABLE page AS SELECT unnest(from_json(?,json_structure(?)), recursive:=true)",
                        [payload, payload],
                    )
                    self.engine.table("page").write_parquet(
                        str(temp), compression="zstd"
                    )
                    check(
                        self.engine.read_parquet(str(temp)).count("*").fetchall()[0][0]
                        == min(size, count - (num - 1) * size)
                    )
                    temp.replace(final)
                complete = num * size >= count
                with self.db:
                    if not existing:
                        self.db.execute(
                            "INSERT INTO files VALUES (?,?)", (name, checksum(final))
                        )
                    self.db.execute(
                        "INSERT INTO pages VALUES (?,?,?,?)", (batch, num, count, name)
                    )
                    if complete and not sample_only:
                        self.db.execute(
                            "UPDATE batches SET done=1 WHERE id=?", (batch,)
                        )
                if complete:
                    return not sample_only
                num += 1
            return False
        except ValueError:
            with self.db:
                self.db.execute("DELETE FROM pages WHERE batch=?", (batch,))
            raise

    def rejected(self, source):
        total = 0
        for (path,) in self.db.execute(
            "SELECT path FROM pages JOIN batches ON batch=id WHERE source=? AND sample=1",
            (source,),
        ):
            part = self.engine.read_parquet(str(self.parts / path))
            if "rejected" in part.columns:
                total += part.filter("rejected=true").count("*").fetchall()[0][0]
        return total

    def active(self, source):
        return [
            path
            for (path,) in self.db.execute(
                """SELECT path FROM pages WHERE batch=(
            SELECT max(id) FROM batches WHERE source=? AND done=1) ORDER BY num""",
                (source,),
            )
        ]

    def records(self, source):
        for name in self.active(source):
            part = self.engine.read_parquet(str(self.parts / name))
            columns = part.columns
            for values in part.fetchall():
                row = dict(zip(columns, values, strict=True))
                if not row.pop("rejected", None):
                    yield row

    def summary(self):
        return {
            source: sum(1 for _ in self.records(source))
            for source in ("outline", "affiliate", "subsidiary", "status")
        }


def pension_rows(records, minimum=400000):
    excluded = set(json.loads(Path(__file__).with_name("exclude.json").read_text()))
    month = None
    seen = {}
    total = 0
    for (
        period,
        name,
        biz,
        addr,
        road,
        area,
        start,
        kind,
        state,
        count,
        amount,
    ) in records:
        if month is None:
            month = period
        check(period == month)
        if state != "1":
            continue
        total += 1
        if not start or not area:
            continue
        identity = json.dumps(
            [name, biz, addr, road, area, start, kind],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        key = hashlib.sha256(identity.encode()).hexdigest()[:24]
        if key in seen:
            seen[key] = None
            continue
        n = int(count)
        seen[key] = False
        if (
            n >= 10
            and key not in excluded
            and public_name(name)
            and re.search("[가-힣a-zA-Z0-9]", name)
        ):
            seen[key] = {"id": key, "n": n, "salary": estimate(period, n, int(amount))}
    check(
        total > minimum
        and (not minimum or sum(v is not None for v in seen.values()) > total * 0.99)
    )
    rows = [r for r in seen.values() if r]
    check(rows)
    return month, sorted(rows, key=lambda r: r["id"])


def demo(store):
    def outline(i):
        return {
            "crno": f"{i:013}",
            "bzno": f"{i:010}",
            "fssCorpUnqNo": f"{i:08}",
            "corpNm": "예시",
            "fstOpegDt": "20250101",
            "lastOpegDt": "20251231",
        }

    store.sync("outline", "demo", lambda n: (2, [outline(n)]), size=1)
    edge = {"crno": outline(1)["crno"], "basDt": "20251231"}
    store.sync(
        "affiliate",
        "demo",
        lambda n: (1, [dict(edge, afilCmpyCrno=outline(2)["crno"])]),
    )
    store.sync("subsidiary", "demo", lambda n: (1, [dict(edge, sbrdEnpNm="예시")]))
    ids = [r["bzno"] for r in links(store.records("outline"))]
    store.sync(
        "status",
        "demo",
        lambda n: (
            len(ids),
            status_rows(ids, [{"b_no": i, "b_stt_cd": "01"} for i in ids], "20251231"),
        ),
    )
