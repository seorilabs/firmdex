"""OpenDART annual reports. Only validated totals cross the publication boundary."""

import calendar
import http.client
import io
import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from collector import Stop, check, encode, request

FIELDS = {
    "id",
    "name",
    "year",
    "receipt",
    "employees",
    "years",
    "salary",
    "payroll",
    "sales",
    "profit",
    "scope",
    "end",
}


def validate(rows):
    check(isinstance(rows, list) and len(rows) <= 30000)
    ids = set()
    for r in rows:
        check(isinstance(r, dict) and r.keys() == FIELDS)
        check(
            all(
                type(r[k]) is int and abs(r[k]) < 10**12
                for k in ("year", "salary", "employees", "payroll", "sales", "profit")
            )
        )
        check(
            2021 <= r["year"] <= date.today().year
            and 0 < r["salary"] < 10000
            and 0 < r["employees"] < 10000000
            and r["payroll"] > 0
            and r["sales"] >= 0
        )
        check(
            all(
                type(r[k]) is str
                for k in FIELDS
                if k
                not in ("year", "salary", "employees", "payroll", "sales", "profit")
            )
        )
        check(
            re.fullmatch("[0-9]{8}", r["id"])
            and r["id"] not in ids
            and re.fullmatch("[0-9]{14}", r["receipt"])
        )
        check(
            re.fullmatch("[0-9]{8}", r["end"])
            and date.fromisoformat(r["end"]).year == r["year"]
            and date.fromisoformat(r["end"]) <= date.fromisoformat(r["receipt"][:8])
        )
        check(
            re.fullmatch(r"[가-힣A-Za-z0-9㈜().,&+· _\-]{1,80}", r["name"])
            and re.search("[가-힣A-Za-z]", r["name"])
            and not re.search(r"(?:\d[ .-]*){7}|[A-Za-z0-9]{32}", r["name"])
        )
        check(
            re.fullmatch(r"\d{1,2}(?:\.\d{1,2})?(?:년)?(?: *\d{1,2}개월)?", r["years"])
            and r["scope"] in ("CFS", "OFS")
        )
        ids.add(r["id"])
    return rows


def status(code):
    if code in ("010", "011", "901"):
        raise Stop("auth")
    if code == "012":
        raise Stop("ip")
    if code == "020":
        raise Stop("quota")
    if code in ("800", "900"):
        raise ConnectionError()
    check(code in ("000", "013"))


class Api:
    def __init__(self, key, budget):
        self.key = key
        self.budget = budget

    def __call__(self, service, **params):
        def read():
            self.budget.charge("opendart", 8000)
            conn = http.client.HTTPSConnection("opendart.fss.or.kr", timeout=35)
            try:
                query = urllib.parse.urlencode(dict(crtfc_key=self.key, **params))
                conn.request(
                    "GET",
                    "/api/" + service + "?" + query,
                    headers={"User-Agent": "Firmdex/1.4", "Accept": "*/*"},
                )
                res = conn.getresponse()
                if res.status == 429:
                    raise Stop("quota")
                if res.status != 200:
                    raise ConnectionError()
                raw = res.read(32 * 1024**2)
                if service.endswith(".xml"):
                    if raw.startswith(b"PK"):
                        return raw
                    code = ET.fromstring(raw).findtext("status")
                    status(code)
                    raise ValueError()
                result = json.loads(raw)
                status(result["status"])
                return result
            except (http.client.HTTPException, OSError):
                raise ConnectionError() from None
            finally:
                conn.close()

        return request(read, time.sleep)


def unpack(raw, name):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(
            z.namelist().count(name) == 1 and z.getinfo(name).file_size < 96 * 1024**2
        )
        return z.read(name)


def corporations(api, db):
    raw = unpack(api("corpCode.xml"), "CORPCODE.xml")
    ids = {}
    for _, node in ET.iterparse(io.BytesIO(raw)):
        if node.tag == "list":
            cid = node.findtext("corp_code")
            check(re.fullmatch("[0-9]{8}", cid) and cid not in ids)
            ids[cid] = (node.findtext("corp_name"), node.findtext("modify_date"))
            node.clear()
    check(len(ids) >= 100000)
    with db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS dart_corps(id TEXT PRIMARY KEY,name TEXT,modified TEXT)"
        )
        db.execute("DELETE FROM dart_corps")
        db.executemany(
            "INSERT INTO dart_corps VALUES (?,?,?)", ((k, *v) for k, v in ids.items())
        )
    return ids


def listing(api, start, end):
    out = []
    page = 1
    while True:
        d = api(
            "list.json",
            bgn_de=start,
            end_de=end,
            pblntf_detail_ty="A001",
            page_count=100,
            page_no=page,
            last_reprt_at="N",
        )
        if d["status"] == "013" and page == 1:
            return []
        if page == 1:
            total = int(d["total_count"])
        check(
            total > 0
            and int(d["total_count"]) == total
            and int(d["total_page"]) == (total + 99) // 100
        )
        check(len(d["list"]) == min(100, total - len(out)))
        out.extend(d["list"])
        if len(out) == total:
            break
        page += 1
    check(
        len({x["rcept_no"] for x in out}) == total
        and all(start <= x["rcept_dt"] <= end for x in out)
    )
    return out


def register(db, events):
    db.execute(
        """CREATE TABLE IF NOT EXISTS annual(receipt TEXT PRIMARY KEY,id TEXT,year INT,month TEXT,name TEXT,priority INT,state TEXT,result TEXT)"""
    )
    db.execute("CREATE INDEX IF NOT EXISTS annual_period ON annual(id,year,state)")
    with db:
        for x in events:
            cid, rc = x["corp_code"], x["rcept_no"]
            check(re.fullmatch("[0-9]{8}", cid) and re.fullmatch("[0-9]{14}", rc))
            m = re.search(r"사업보고서\s*\((\d{4})\.(\d{2})\)", x["report_nm"])
            if not m or int(m[1]) < 2021:
                continue
            check(1 <= int(m[2]) <= 12)
            flags = x.get("rm") or ""
            state = (
                "withdrawn"
                if "철" in flags
                else "superseded"
                if "정" in flags
                else "pending"
            )
            if "정정" in x["report_nm"] and state == "pending":
                db.execute(
                    "UPDATE annual SET state='superseded' WHERE id=? AND year=? AND month=? AND state='done' AND substr(receipt,1,8)<?",
                    (cid, int(m[1]), m[2], rc[:8]),
                )
            priority = (
                -1
                if cid in ("00164742", "00126380", "00164779", "00266961", "00258801")
                and m[1] == "2025"
                else 0
                if "정정" in x["report_nm"]
                else 1
                if x["corp_cls"] == "Y"
                else 2
            )
            db.execute(
                """INSERT INTO annual VALUES(?,?,?,?,?,?,?,NULL)
    ON CONFLICT(receipt) DO UPDATE SET state=excluded.state
    WHERE excluded.state!='pending' AND annual.state!='withdrawn'""",
                (rc, cid, int(m[1]), m[2], x["corp_name"], priority, state),
            )


def discover(api, db, today):
    db.execute(
        "CREATE TABLE IF NOT EXISTS annual_windows(start TEXT PRIMARY KEY,until TEXT)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS annual_cursor(id INTEGER PRIMARY KEY, day TEXT)"
    )
    prev = db.execute("SELECT day FROM annual_cursor WHERE id=1").fetchone()
    since = min(today, date.fromisoformat(prev[0]) if prev else today) - timedelta(
        days=7
    )
    register(db, [])

    def pull(a, b):
        events = listing(api, a.strftime("%Y%m%d"), b.strftime("%Y%m%d"))
        register(db, events)

    while since <= today:
        end = min(since + timedelta(days=30), today)
        pull(since, end)
        since = end + timedelta(days=1)
    with db:
        db.execute(
            "INSERT OR REPLACE INTO annual_cursor VALUES(1,?)", (today.isoformat(),)
        )
    # Revisit historical months to find withdrawals attached to original filings.
    refreshed = 0
    for year in range(today.year, today.year - 6, -1):
        for month in range(12, 0, -1):
            start = date(year, month, 1)
            if start > today:
                continue
            end = min(today, date(year, month, calendar.monthrange(year, month)[1]))
            old = db.execute(
                "SELECT until FROM annual_windows WHERE start=?", (start.isoformat(),)
            ).fetchone()
            if (
                old
                and old[0] >= end.isoformat()
                and (year * 12 + month) % 7 != today.toordinal() % 7
            ):
                continue
            pull(start, end)
            with db:
                db.execute(
                    "INSERT OR REPLACE INTO annual_windows VALUES(?,?)",
                    (start.isoformat(), end.isoformat()),
                )
            refreshed += 1
    return refreshed


def num(v):
    check(re.fullmatch(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)", v.strip()))
    return int(v.replace(",", ""))


def staff(xml, rows, year):
    groups = re.findall(
        r'<TABLE-GROUP ACLASS="EMPLOYEE"[^>]*>(.*?)</TABLE-GROUP>', xml, re.DOTALL
    )
    check(len(groups) == 1 and rows)
    s = groups[0]
    check(re.search(r'AUNIT="WON" AUNITVALUE="3"[^>]*>\s*\(단위\s*:\s*백만원\)', s))
    dates = re.findall(r'AUNIT="BASE_DT" AUNITVALUE="(\d{8})"', s)
    check(
        len(dates) == 1
        and dates[0][:4] == str(year)
        and all(x["stlm_dt"].replace("-", "") == dates[0] for x in rows)
    )

    def field(code):
        vals = re.findall('ACODE="EMP_' + code + '"[^>]*>([^<]*)<', s)
        check(len(vals) == 1)
        return vals[0].strip()

    count = num(field("CNT"))
    payroll = num(field("AICT"))
    # A sex subtotal can coexist with a complete breakdown by division.
    parts = defaultdict(list)
    for x in rows:
        parts[x["fo_bbm"].replace(" ", "") == "성별합계"].append(x)
    for group in parts.values():
        check(sum(num(x["sm"]) for x in group) == count)
    paid = parts.get(True) or rows
    check(
        abs(sum(num(x["fyer_salary_totamt"]) for x in paid) - payroll * 1000000)
        <= len(paid) * 1000000
    )
    return {
        "end": dates[0],
        "employees": count,
        "payroll": payroll,
        "years": field("AVYT"),
        "salary": num(field("VICT")),
    }


def finance(rows, end):
    scope = "CFS" if any(x["fs_div"] == "CFS" for x in rows) else "OFS"

    def value(names):
        choices = [
            x
            for x in rows
            if x["fs_div"] == scope and x["sj_div"] == "IS" and x["account_nm"] in names
        ]
        check(len(choices) == 1)
        x = choices[0]
        check(x["currency"] == "KRW" and re.sub(r"\D", "", x["thstrm_dt"])[-8:] == end)
        return int(Decimal(num(x["thstrm_amount"])) / 1000000)

    return {
        "scope": scope,
        "sales": value(["매출액", "영업수익"]),
        "profit": value(["영업이익", "영업이익(손실)"]),
    }


def fetch(api, item):
    cid, year, month, name, rc = item

    def query(service):
        rows = api(service, corp_code=cid, bsns_year=year, reprt_code="11011").get(
            "list"
        )
        check(rows and all(x["corp_code"] == cid and x["rcept_no"] == rc for x in rows))
        return rows

    rows = query("empSttus.json")
    accounts = query("fnlttSinglAcnt.json")
    xml = unpack(api("document.xml", rcept_no=rc), rc + ".xml").decode()
    r = {"id": cid, "year": year, "receipt": rc, "name": name} | staff(xml, rows, year)
    check(r["end"][4:6] == month)
    return r | finance(accounts, r["end"])


def process(store, fetch_one, limit):
    db = store.db
    pending = db.execute(
        """SELECT id,year,month,name,receipt FROM annual WHERE state='pending'
 ORDER BY (priority!=-1), (year>=CAST(strftime('%Y','now','+9 hours') AS INT)),year DESC,priority,month DESC,receipt LIMIT ?""",
        (limit,),
    ).fetchall()
    grouped = defaultdict(list)
    for item in pending:
        try:
            r = fetch_one(item)
            validate([r])
            check((r["id"], r["year"], r["receipt"]) == (item[0], item[1], item[4]))
            grouped[r["year"]].append(r)
        except (ValueError, KeyError, TypeError, zipfile.BadZipFile, IndexError):
            with db:
                db.execute("UPDATE annual SET state='held' WHERE receipt=?", (item[4],))
    for year, rows in grouped.items():
        store.write("dart", str(year), rows)
    return len(pending)


def selected(db):
    return validate(
        [
            json.loads(r)
            for (r,) in db.execute("""WITH latest AS
 (SELECT id,max(year) y FROM annual WHERE state='done' OR (state IN ('withdrawn','superseded') AND result IS NOT NULL) GROUP BY id)
 SELECT a.result FROM annual a JOIN latest l ON a.id=l.id AND a.year=l.y
 WHERE a.state='done' AND (SELECT count(*) FROM annual b WHERE b.id=a.id AND b.year=a.year AND b.state NOT IN ('superseded','withdrawn'))=1 ORDER BY a.id""")
        ]
    )


def compare_release(previous, rows, removed):
    old = {x["id"]: x for x in validate(previous)}
    current = {x["id"]: x for x in validate(rows)}
    check(
        isinstance(removed, list)
        and all(
            isinstance(cid, str) and re.fullmatch("[0-9]{8}", cid) for cid in removed
        )
    )
    check(
        old.keys() - current.keys() <= set(removed)
        and not current.keys() & set(removed)
    )
    for cid in current.keys() & old.keys():
        check(current[cid]["end"] >= old[cid]["end"])


def result_file(db, parts):
    import duckdb
    from collector import checksum

    rows = selected(db)
    wanted = {r["receipt"]: r for r in rows}
    with duckdb.connect(config={"threads": 1}) as engine:
        for name, sha in db.execute(
            "SELECT path,sha FROM files WHERE path LIKE 'dart-%'"
        ):
            path = parts / name
            check(checksum(path) == sha)
            table = engine.read_parquet(str(path))
            for values in table.fetchall():
                actual = dict(zip(table.columns, values))
                if actual["receipt"] in wanted:
                    check(wanted.pop(actual["receipt"]) == actual)
    check(not wanted)
    removed = sorted(
        {
            cid
            for (cid,) in db.execute(
                "SELECT id FROM annual WHERE state IN ('withdrawn','superseded') AND result IS NOT NULL"
            )
        }
        - {r["id"] for r in rows}
    )
    compare_release([], rows, removed)
    return {"rows": rows, "removed": removed}


def collect_annual(store, budget, today, limit):
    import hashlib

    from operations import capacity

    api = Api(Path("/opendart/key").read_text(), budget)
    db = store.db
    ids = corporations(api, db)
    print("dart corporations", len(ids))
    refreshed = discover(api, db, today)
    print(
        "dart months",
        refreshed,
        "filings",
        db.execute("SELECT count(*) FROM annual").fetchone()[0],
    )

    def retrieve(item):
        check(item[0] in ids)
        return fetch(api, item)

    check(0 < limit <= 2000)
    for i in range(0, limit, 50):
        capacity(store.root, True)
        n = process(store, retrieve, min(limit - i, 50))
        print(
            "dart processed",
            n,
            "states",
            db.execute("SELECT state,count(*) FROM annual GROUP BY state").fetchall(),
        )
        if n < 50:
            break
    data = result_file(db, store.parts)
    check(data["rows"])
    print("dart public", len(data["rows"]))
    return hashlib.sha256(encode(data).encode()).hexdigest()
