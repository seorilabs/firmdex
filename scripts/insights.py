"""Generate only public, receipt-matched metrics. Private identifiers stay offline."""

from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import median
import json
import re

from collector import check

HERE = Path(__file__).parent
DATA = Path("static/data")
SECTORS = [
    (1, 3, "농림어업"),
    (5, 8, "광업"),
    (10, 34, "제조"),
    (35, 35, "전기·가스"),
    (36, 39, "환경"),
    (41, 42, "건설"),
    (45, 47, "도소매"),
    (49, 52, "운수"),
    (55, 56, "숙박·음식"),
    (58, 63, "정보통신"),
    (64, 66, "금융·보험"),
    (68, 68, "부동산"),
    (70, 73, "전문·과학"),
    (74, 76, "사업지원"),
    (85, 85, "교육"),
    (86, 87, "보건·복지"),
    (90, 91, "예술·여가"),
    (94, 96, "기타 서비스"),
]


def tenure(value):
    value = value.strip()
    if re.fullmatch(r"\d+(?:\.\d+)?년?", value):
        return float(value.removesuffix("년"))
    if re.fullmatch(r"\d+개월", value):
        return int(value.removesuffix("개월")) / 12
    m = re.fullmatch(r"(\d+)년\s*(?:(\d+)개월)?", value)
    if m and int(m[2] or 0) < 12:
        return int(m[1]) + int(m[2] or 0) / 12


def matched(pairs):
    left, right = defaultdict(set), defaultdict(set)
    for a, b in pairs:
        left[a].add(b)
        right[b].add(a)
    return {
        a: b
        for a, items in left.items()
        if len(items) == 1
        for b in items
        if len(right[b]) == 1 and a and b
    }


def group_pay(rows):
    if len(rows) >= 3 and all(n and n > 0 for _, n in rows):
        return sum(pay * n for pay, n in rows) / sum(n for _, n in rows)


def cohorts(before, after, kind):
    """Same identified population. A business closure is not a corporate dissolution."""
    valid = (
        ("active", "paused", "closed")
        if kind == "business"
        else ("active", "dissolved")
    )
    groups = defaultdict(list)
    for key, year in before.items():
        groups[year].append(after.get(key))
    result = []
    for year, states in sorted(groups.items()):
        if len(states) < 30:
            continue
        counts = {k: states.count(k) for k in valid}
        result.append(
            dict(
                year=year,
                count=len(states),
                unknown=len(states) - sum(counts.values()),
                **counts,
            )
        )
    return result


def extras(f, review):
    code, primary, standalone = review.get(
        f["receipt"], ["", [f["sales"] * 10**6, f["profit"] * 10**6], None]
    )
    if f["scope"] == "OFS":
        standalone = primary
    sector = next(
        (name for lo, hi, name in SECTORS if code and lo <= int(code) <= hi), "미분류"
    )
    sales, profit = primary
    check(all(abs(v / 1e6 - f[k]) <= 1 for v, k in zip(primary, ["sales", "profit"])))
    separate, earnings = standalone or (None, None)
    return dict(
        id=f["id"],
        name=f["name"],
        year=f["year"],
        scope=f["scope"],
        industry=sector,
        pay=f["salary"] * 100,
        staff=f["employees"],
        years=tenure(f["years"]),
        payroll=f["payroll"] / 100 if f.get("payroll") is not None else None,
        sales=sales / 1e8,
        profit=profit / 1e8,
        margin=profit * 100 / sales if sales > 0 else None,
        perSales=separate / 10000 / f["employees"]
        if standalone and f["employees"]
        else None,
        perProfit=earnings / 10000 / f["employees"]
        if standalone and f["employees"]
        else None,
        separateMargin=earnings * 100 / separate if separate and separate > 0 else None,
    )


def peers(rows):
    groups = defaultdict(list)
    for r in rows:
        if r["industry"] != "미분류" and r["separateMargin"] is not None:
            groups[r["year"], r["industry"]].append(r)
    for group in groups.values():
        if len(group) < 10:
            continue
        wage = median(x["pay"] for x in group)
        margin = median(x["separateMargin"] for x in group)
        for r in group:
            r.update(
                peerCount=len(group),
                payGap=r["pay"] - wage,
                marginGap=r["separateMargin"] - margin,
            )


def write(path, payload):
    path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    )


def generate():
    filings = json.loads((DATA / "filings.json").read_text())
    review = json.loads((HERE / "finance.json").read_text())
    date.fromisoformat(review["asof"])
    rows = [extras(f, review["rows"]) for f in filings]
    peers(rows)
    checked = sum(f["receipt"] in review["rows"] for f in filings)
    work = json.loads((DATA / "growth.json").read_text())
    joined = HERE / "verified-aggregates.json"
    public = dict(groups=[], cohorts=[], links=[])
    if joined.exists():
        from insight_sources import validate_export

        public = validate_export(json.loads(joined.read_text()), filings, work)
    write(
        DATA / "insights.json",
        dict(
            version=1,
            source="OpenDART",
            asof=review["asof"],
            checked=checked,
            missing=len(rows) - checked,
            rows=rows,
            **public,
        ),
    )
    print("insights", len(rows), checked, len(work["rows"]))


if __name__ == "__main__":
    generate()
