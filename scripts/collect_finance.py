"""Refresh reviewed public receipt-level figures. Never store company API responses."""

import json, re, sqlite3
from datetime import datetime
from pathlib import Path
from annual import Api, num
from collector import check
from operations import Budget, KST


def figures(accounts, end, scope):
    def amount(names):
        rows = [
            r
            for r in accounts
            if r["fs_div"] == scope and r["sj_div"] == "IS" and r["account_nm"] in names
        ]
        if len(rows) != 1:
            return None
        row = rows[0]
        check(
            row["currency"] == "KRW" and re.sub(r"\D", "", row["thstrm_dt"])[-8:] == end
        )
        return num(row["thstrm_amount"])

    sales = amount(["매출액", "영업수익"])
    profit = amount(["영업이익", "영업이익(손실)"])
    return [sales, profit] if None not in (sales, profit) else None


def collect(api, filings):
    out = {}
    for f in filings:
        cid = f["id"]
        info = api("company.json", corp_code=cid)
        check(info.get("corp_code") == cid)
        code = info.get("induty_code", "")
        accounts = api(
            "fnlttSinglAcnt.json",
            corp_code=cid,
            bsns_year=f["year"],
            reprt_code="11011",
        ).get("list", [])
        check(
            accounts
            and all(
                x["corp_code"] == cid and x["rcept_no"] == f["receipt"]
                for x in accounts
            )
        )
        primary = figures(accounts, f["end"], f["scope"])
        check(
            primary
            and all(
                abs(v / 1e6 - f[k]) <= 1 for v, k in zip(primary, ["sales", "profit"])
            )
        )
        out[f["receipt"]] = [
            code[:2] if re.fullmatch("[0-9]{2,6}", code) else "",
            primary,
            figures(accounts, f["end"], "OFS"),
        ]
    return out


if __name__ == "__main__":
    import sys

    (key,) = re.findall(r"\b[a-fA-F0-9]{40}\b", Path(sys.argv[1]).read_text())
    Path(".cache").mkdir(exist_ok=True)
    today = datetime.now(KST).date()
    api = Api(key, Budget(sqlite3.connect(".cache/requests.sqlite"), today.isoformat()))
    rows = collect(api, json.loads(Path("static/data/filings.json").read_text()))
    target = Path(sys.argv[2])
    with target.open("x") as f:
        json.dump(dict(asof=today.isoformat(), rows=rows), f, separators=(",", ":"))
    print("verified", len(rows), "standalone", sum(r[2] != None for r in rows.values()))
