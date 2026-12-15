"""Offline aggregation. Inputs are reviewed private evidence, never web assets."""

from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import median
import hashlib, json, re, sys
from collector import check, encode
from insights import matched, group_pay, cohorts, DATA


def digest(filings):
    return hashlib.sha256(
        encode(sorted((r["id"], r["receipt"]) for r in filings)).encode()
    ).hexdigest()


def membership(pages, asof, outline):
    """Read complete official FTC appnGroupAffiListApi XML pages for one designation."""
    from xml.etree import ElementTree
    from company import links

    stamp = date.fromisoformat(asof)
    members = []
    total = None
    for i, page in enumerate(pages, 1):
        root = ElementTree.fromstring(page)
        check(
            root.findtext(".//resultCode") in ("00", "0000")
            and int(root.findtext(".//pageNo")) == i
        )
        n = int(root.findtext(".//totalCount"))
        check(n and total in (None, n))
        total = n
        for row in root.findall(".//appnGroupAffi"):
            members.append((row.findtext("jurirno"), row.findtext("unityGrupNm")))
    check(total == len(members) == len(set(members)))
    day = stamp.strftime("%Y%m%d")
    mapping = links(row for row in outline if row["start"] <= day <= row["end"])
    return dict(
        source="FTC",
        asof=asof,
        year=stamp.year,
        complete=True,
        members=members,
        verifiedLegalToDart=[(r["crno"], r["dart"]) for r in mapping],
        averageHeadcounts={},
    )


def status_period(outline, states, start, end):
    """Reduce same-day normalized NTS observations without carrying status forward."""
    from company import digits

    dates = [date.fromisoformat(d).strftime("%Y%m%d") for d in (start, end)]
    legal = matched(
        (r["crno"], r["bzno"]) for r in outline if r["start"] <= dates[0] <= r["end"]
    )
    founded = defaultdict(set)
    for r in outline:
        if (
            r["start"] <= dates[0] <= r["end"]
            and legal.get(r["crno"]) == r["bzno"]
            and digits(r["founded"], 8)
        ):
            founded[r["bzno"]].add(date.fromisoformat(r["founded"]).year)
    names = {"01": "active", "02": "paused", "03": "closed"}
    initial, later = [], []
    for row in states:
        key = row["bzno"]
        state = names.get(row["status"], "unknown")
        if row["asof"] == dates[0] and len(founded[key]) == 1:
            initial.append((key, next(iter(founded[key])), state))
        if row["asof"] == dates[1]:
            later.append((key, state))
    return dict(
        kind="business",
        source="NTS",
        start=start,
        end=end,
        baseline=initial,
        followup=later,
    )


def observation_start(row):
    start = date.fromisoformat(row["start"])
    end = date.fromisoformat(row["end"])
    check(
        start < end <= date.today() and (end.month, end.day) == (start.month, start.day)
    )
    return start


def aggregate(source, filings, work):
    reports = {r["id"]: r for r in filings}
    sites = {row[0] for row in work["rows"]}
    pairs = []
    for r in source.get("sites", []):
        f = reports.get(r["id"])
        if not f or f["receipt"] != r["receipt"] or r["site"] not in sites:
            continue
        if r["month"] != work["month"] or r["prior"] != work["prior"]:
            continue
        if (
            re.fullmatch(r"\d{10}", r["business"])
            and r["business"] == r["officialBusiness"]
            and r["addressVerified"] is True
            and r["sourceReference"]
        ):
            pairs.append((r["id"], r["site"]))
    groups = []
    for batch in source.get("memberships", []):
        check(batch["source"] == "FTC" and batch["complete"] is True)
        members = defaultdict(set)
        seen = {}
        for legal, name in batch["members"]:
            check(
                re.fullmatch(r"\d{13}", legal) and seen.setdefault(legal, name) == name
            )
            members[name].add(legal)
        mapping = matched(batch["verifiedLegalToDart"])
        for name, ids in members.items():
            selected = [
                reports[mapping[k]]
                for k in ids
                if mapping.get(k) in reports
                and reports[mapping[k]]["year"] == batch["year"]
            ]
            if len(selected) < 3:
                continue
            sample = [
                (r["salary"] * 100, batch["averageHeadcounts"].get(r["receipt"]))
                for r in selected
            ]
            check(all(n is None or type(n) is int and n > 0 for _, n in sample))
            groups.append(
                dict(
                    name=name,
                    year=batch["year"],
                    asof=batch["asof"],
                    total=len(ids),
                    count=len(sample),
                    average=group_pay(sample),
                    median=median(a for a, _ in sample),
                )
            )
    states = []
    for batch in source.get("observations", []):
        kind = batch["kind"]
        check((kind, batch["source"]) in [("business", "NTS"), ("legal", "registry")])
        start = observation_start(batch)
        seen_baseline = set()
        before = {}
        after = {}
        for key, year, status in batch["baseline"]:
            check(
                key not in seen_baseline
                and re.fullmatch(r"\d{10}" if kind == "business" else r"\d{13}", key)
            )
            seen_baseline.add(key)
            if status == "active" and 1800 <= year <= start.year:
                before[key] = year
        for key, status in batch["followup"]:
            check(key not in after)
            after[key] = status
        for row in cohorts(before, after, kind):
            states.append(dict(row, kind=kind, start=batch["start"], end=batch["end"]))
    return validate_export(
        dict(
            receipts=digest(filings),
            month=work["month"],
            groups=groups,
            cohorts=states,
            links=sorted(matched(pairs).items()),
        ),
        filings,
        work,
    )


def validate_export(payload, filings, work):
    check(payload["receipts"] == digest(filings) and payload["month"] == work["month"])
    companies = {r["id"] for r in filings}
    sites = {r[0] for r in work["rows"]}
    check(len(matched(payload["links"])) == len(payload["links"]))
    for a, b in payload["links"]:
        check(a in companies and b in sites)
    for g in payload["groups"]:
        check(set(g) == {"name", "year", "total", "count", "asof", "average", "median"})
        check(
            re.fullmatch(r"[가-힣A-Za-z0-9 .&()-]{1,50}", g["name"])
            and not re.search(r"\d{6}", g["name"])
        )
        check(
            3 <= g["count"] <= g["total"]
            and g["year"] == date.fromisoformat(g["asof"]).year
        )
        check(g["median"] > 0 and (g["average"] is None or g["average"] > 0))
    for row in payload["cohorts"]:
        check(row["kind"] in ("business", "legal"))
        fields = {"active", "unknown"} | (
            {"closed", "paused"} if row["kind"] == "business" else {"dissolved"}
        )
        check(set(row) == fields | {"kind", "year", "count", "start", "end"})
        start = observation_start(row)
        check(type(row["year"]) is int and 1800 <= row["year"] <= start.year)
        check(all(type(row[k]) is int and row[k] >= 0 for k in fields))
        check(sum(row[k] for k in fields) == row["count"] >= 30)
    return {k: payload[k] for k in ("groups", "cohorts", "links")}


if __name__ == "__main__":
    read = lambda p: Path(p).read_text()
    filings = json.loads(read(DATA / "filings.json"))
    work = json.loads(read(DATA / "growth.json"))
    source = json.loads(read(sys.argv[1]))
    if "outline" in source:
        outline = source["outline"]
        for spec in source.get("ftc", []):
            batch = membership(
                [Path(p).read_bytes() for p in spec["pages"]], spec["asof"], outline
            )
            batch["averageHeadcounts"] = spec.get("averageHeadcounts", {})
            source.setdefault("memberships", []).append(batch)
        for start, end in source.get("periods", []):
            source.setdefault("observations", []).append(
                status_period(outline, source["states"], start, end)
            )
    out = aggregate(source, filings, work)
    with Path(sys.argv[2]).open("x") as target:
        target.write(encode(dict(out, receipts=digest(filings), month=work["month"])))
