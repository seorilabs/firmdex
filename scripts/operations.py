"""Single writer, scheduled on the private ARM node."""

import re
import shutil
import sqlite3
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from collector import Stop, check, sample
from company import CompanyStore, day, digits, normalize
from company_api import FSC, NTS, PORTAL, Api, compare
from publication import validate

ROOT = Path("/store")
KST = ZoneInfo("Asia/Seoul")


def check_space(used, free, history):
    if free < 50 or used >= 30 or history and used >= 25.5:
        raise OSError("storage floor")
    return "warning" if used >= 21 else "ok"


def capacity(root, history=False):
    size = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    if (
        check_space(
            (size + 256 * 1024**2) / 2**30,
            shutil.disk_usage(root).free / 2**30,
            history,
        )
        == "warning"
    ):
        print("warning: disk usage over 70%")


def exclude_reason(source, row):
    if source == "outline":
        if digits(row.get("crno"), 13) and "corpNm" in row and not row["corpNm"]:
            check(day(row.get("fstOpegDt")) <= day(row.get("lastOpegDt")))
            return "missing-name"
        if row.get("crno") == "0" * 13 and row.get("corpNm"):
            return "zero"
    elif digits(row.get("crno"), 13) and day(row.get("basDt")):
        if (
            source == "affiliate"
            and "afilCmpyNm" in row
            and "afilCmpyCrno" in row
            and not row["afilCmpyNm"]
            and not digits(row["afilCmpyCrno"], 13)
        ):
            return "absent"
        if source == "subsidiary" and "sbrdEnpNm" in row and not row["sbrdEnpNm"]:
            return "unnamed"


def quarantine(source, row):
    reason = exclude_reason(source, row)
    if reason:
        return {"rejected": reason}
    return normalize(source, row)


def staged(source, row):
    required = {
        "outline": {"crno", "corpNm", "fstOpegDt", "lastOpegDt"},
        "affiliate": {"crno", "basDt", "afilCmpyNm", "afilCmpyCrno"},
        "subsidiary": {"crno", "basDt", "sbrdEnpNm"},
    }
    check(required[source] <= row.keys())
    check(not any(isinstance(row[k], (list, dict)) for k in required[source]))
    try:
        check(all(row[k] is None or isinstance(row[k], str) for k in required[source]))
        return quarantine(source, row)
    except ValueError:
        # A malformed row contributes only its reason code, never an identity.
        return {
            "rejected": "invalid-id" if not digits(row["crno"], 13) else "invalid-value"
        }


def reconcile(total, valid, bad):
    check(total == valid + bad and valid > 0)
    return valid


def due_numbers(numbers, prior, today):
    cutoff = (date.fromisoformat(today) - timedelta(days=30)).strftime("%Y%m%d")
    return sorted(n for n in numbers if prior.get(n, "") <= cutoff)


class Budget:
    def __init__(self, db, day):
        self.db, self.day = db, day
        db.execute(
            "CREATE TABLE IF NOT EXISTS budget(day TEXT,provider TEXT,used INTEGER,PRIMARY KEY(day,provider))"
        )
        self.lock = threading.Lock()

    def charge(self, provider, limit):
        with self.lock, self.db:
            changed = self.db.execute(
                """INSERT INTO budget VALUES (?,?,1) ON CONFLICT(day,provider)
                DO UPDATE SET used=used+1 WHERE used<?""",
                (self.day, provider, limit),
            )
            if not changed.rowcount:
                raise Stop("quota")


class Daily(Api):
    def __init__(self, root):
        super().__init__(Path("/auth/key").read_text(), 25)
        self.left = 25000
        self.db = sqlite3.connect(root / "requests.sqlite", check_same_thread=False)
        self.budget = Budget(self.db, datetime.now(KST).strftime("%Y%m%d"))

    def charge(self, url):
        if url.startswith(FSC):
            self.budget.charge("fsc", 9000)
        elif url.startswith(NTS):
            self.budget.charge("nts", 15000)
        else:
            self.budget.charge("nps", 120)


def ingest(store, api, source, stamp, filters):
    # Keep the writer ordered. Only a bounded window of HTTP responses is in flight.
    pending = {}
    total = None
    with ThreadPoolExecutor(max_workers=6) as pool:

        def fetch(i):
            nonlocal total
            if i % 25 == 1:
                capacity(store.root, source == "outline")
            if i % 50 == 1:
                print(source, "page", i)
            result = (
                pending.pop(i).result()
                if i in pending
                else api.page(source, i, **filters)
            )
            total = result[0]
            for n in range(i + 1, min(i + 7, (total + 999) // 1000 + 1)):
                if n not in pending:
                    pending[n] = pool.submit(api.page, source, n, **filters)
            return result

        store.sync(source, stamp, fetch, transform=staged)
    return counts(store, source)


def counts(store, source):
    paths = store.active(source)
    check(paths)
    total = store.db.execute(
        "SELECT total FROM pages WHERE batch=(SELECT max(id) FROM batches WHERE source=? AND done=1) LIMIT 1",
        (source,),
    ).fetchone()[0]
    reasons = Counter()
    valid = 0
    for name in paths:
        part = store.engine.read_parquet(str(store.parts / name))
        if "rejected" in part.columns:
            for reason, n in store.engine.execute(
                "SELECT rejected,count(*) FROM read_parquet(?) GROUP BY rejected",
                [str(store.parts / name)],
            ).fetchall():
                if reason:
                    reasons[reason] += n
                else:
                    valid += n
        else:
            valid += part.count("*").fetchall()[0][0]
    # Count only distinct normalized records, preserving genuine historical changes.
    unique = store.engine.execute(
        """SELECT count(DISTINCT sha256(to_json(t)))
       FROM read_parquet(?, union_by_name=true) t WHERE crno IS NOT NULL""",
        [[str(store.parts / p) for p in paths]],
    ).fetchall()[0][0]
    check(0 < unique <= valid)
    print(
        source,
        "total",
        total,
        "unique",
        unique,
        "duplicates",
        valid - unique,
        "excluded",
        dict(reasons),
    )
    check(
        reasons.keys()
        <= {"absent", "unnamed", "zero", "invalid-id", "invalid-value", "missing-name"}
    )
    return reconcile(total, unique, sum(reasons.values()) + valid - unique)


def business_ids(store):
    # The full history stays on disk. Use only unambiguous, newest legal identities.
    db = store.engine
    paths = [str(store.parts / p) for p in store.active("outline")]
    result = db.execute(
        """WITH current_rows AS (
        SELECT DISTINCT crno,bzno,dart FROM read_parquet(?,union_by_name=true)
        WHERE crno IS NOT NULL QUALIFY dense_rank() OVER(PARTITION BY crno ORDER BY "end" DESC)=1
        ), eligible AS (
        SELECT *,count(*) OVER(PARTITION BY crno) a,count(*) OVER(PARTITION BY bzno) b,
        count(*) OVER(PARTITION BY dart) c FROM current_rows)
        SELECT bzno FROM eligible WHERE bzno<>'' AND a=1 AND b=1 AND (dart='' OR c=1) ORDER BY bzno""",
        [paths],
    )
    return [n for (n,) in result.fetchall()]


def status(store, api, stamp):
    db = store.db
    db.execute("CREATE TABLE IF NOT EXISTS checked(bzno TEXT PRIMARY KEY,day TEXT)")
    ids = business_ids(store)
    check(ids)
    due = due_numbers(ids, dict(db.execute("SELECT * FROM checked")), stamp)
    print("eligible", len(ids), "due", len(due))
    if due:

        def fetch(n):
            if n % 100 == 1:
                capacity(store.root)
                print("status page", n)
            return len(due), api.statuses(due[(n - 1) * 100 : n * 100], stamp)

        store.sync("status", stamp, fetch, size=100)
        with db:
            db.executemany(
                "INSERT OR REPLACE INTO checked VALUES (?,?)", [(i, stamp) for i in due]
            )
    return len(ids)


def pension(store, api):
    raw = api.read(PORTAL + "data/15083277/fileData.do").decode()
    latest = re.search(r"fn_fileDataDown\('15083277', '(uddi:[\w-]+)'", raw)[1]
    history = api.read(
        PORTAL
        + "tcs/dss/selectHistAndCsvData.do?publicDataPk=15083277&publicDataDetailPk="
        + latest
    ).decode()
    keys = list(
        dict.fromkeys([latest] + re.findall('data-public-pk="(uddi:[\\w-]+)"', history))
    )[:13]
    check(len(keys) == 13)
    last = None
    for i, key in enumerate(keys):
        capacity(store.root, i > 0)
        old = store.db.execute(
            "SELECT period,path FROM versions WHERE source='nps' AND entity=? ORDER BY CAST(revision AS INT) DESC LIMIT 1",
            (key[5:],),
        ).fetchone()
        if old and i:
            month, path = old
        else:
            month, file_id, rows = api.pension_file(key)
            check(len(rows) > 100000)
            store.pension(month, file_id, rows)
            del rows
            path = store.db.execute(
                "SELECT path FROM versions WHERE source='nps' AND entity=? ORDER BY CAST(revision AS INT) DESC LIMIT 1",
                (file_id,),
            ).fetchone()[0]
        count = (
            store.engine.read_parquet(str(store.parts / path))
            .count("*")
            .fetchall()[0][0]
        )
        print("pension", month, count)
        number = int(month[:4]) * 12 + int(month[-2:])
        if i == 0:
            current = count
        else:
            check(last - number == 1)
        last = number
    return current


def collect(store, api, today):
    stamp = today.strftime("%Y%m%d")
    week = (today - timedelta(days=today.weekday())).strftime("%Y%m%d")
    result = {}
    for source in ["outline", "subsidiary"]:
        result[source] = ingest(store, api, source, week, {})
    for delta in range(1, 9):
        asof = today - timedelta(days=delta)
        filters = {"basDt": asof.strftime("%Y%m%d")}
        if api.page("affiliate", 1, **filters)[0]:
            result["affiliate"] = ingest(
                store, api, "affiliate", filters["basDt"], filters
            )
            break
    check("affiliate" in result)
    result["asof"] = asof.isoformat()
    result["matched"] = len(compare(api, sample()))
    result["pension"] = pension(store, api)
    result["status"] = status(store, api, stamp)
    return validate(result)


def run_batch(store, api, today):
    from archive import snapshot

    store.annual_hash = None
    result = None
    try:
        result = collect(store, api, today)
        if Path("/opendart/key").is_file():
            import os
            from annual import collect_annual

            try:
                store.annual_hash = collect_annual(
                    store, api.budget, today, int(os.environ.get("DART_LIMIT", "1200"))
                )
            except Exception as exc:
                print(
                    "dart stopped",
                    type(exc).__name__,
                    str(exc) if isinstance(exc, Stop) else "",
                )
                if not isinstance(exc, Stop) or str(exc) != "quota":
                    raise
    finally:
        capacity(store.root)
        snapshot(store, result, today)
    return result


def main():

    with CompanyStore(ROOT) as store:
        store.engine.execute("SET memory_limit='630MB'")
        store.engine.execute("SET temp_directory='/store/spill'")
        store.engine.execute("SET max_temp_directory_size='1GB'")
        capacity(ROOT)
        api = Daily(ROOT)
        today = datetime.now(KST).date()
        result = run_batch(store, api, today)
        print(
            "completed",
            result,
            "peak bytes",
            Path("/sys/fs/cgroup/memory.peak").read_text().strip(),
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import traceback

        print(
            "stopped",
            type(exc).__name__,
            str(exc) if isinstance(exc, Stop) else "",
            [
                (t.name, t.lineno)
                for t in traceback.extract_tb(exc.__traceback__)
                if t.filename.startswith("/app/")
            ],
        )
        sys.exit(1)
