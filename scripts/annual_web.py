"""Verify restored public records and build the static search shards."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

from annual import compare_release
from collector import check, encode

ROOT = Path("static/data")
EMPTY = {"rows": [], "removed": []}
REPO = "seorilabs/firmdex"
# Only the verified first release can bootstrap a site without annual.json.
FIRST_RELEASE = "e01e03a0b31806726951d149e439962c2a22e33f403d469d10c0110901e2ea6e"


def decode(raw):
    check(len(raw) < 16 * 1024**2)
    d = json.loads(raw)
    check(isinstance(d, dict) and d.keys() == EMPTY.keys())
    compare_release([], d["rows"], d["removed"])
    return d


def install():
    try:
        with urllib.request.urlopen(
            "https://firmdex.seorilabs.com/data/annual.json", timeout=45
        ) as r:
            prev = decode(r.read(16 * 1024**2))
    except urllib.error.HTTPError as e:
        if e.code != 404 or os.getenv("FIRMDEX_ANNUAL") != FIRST_RELEASE:
            raise
        prev = EMPTY
    digest = os.getenv("FIRMDEX_ANNUAL", "")
    current = prev
    if digest:
        check(re.fullmatch("[a-f0-9]{64}", digest))
        name = f"annual-{digest}.json"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [
                    "gh",
                    "release",
                    "download",
                    "annual-data",
                    "--repo",
                    REPO,
                    "--pattern",
                    name,
                    "--dir",
                    tmp,
                ],
                check=True,
            )
            raw = (Path(tmp) / name).read_bytes()
            check(hashlib.sha256(raw).hexdigest() == digest)
            current = decode(raw)
            compare_release(prev["rows"], current["rows"], current["removed"])
    (ROOT / "annual.json").write_text(encode(current))


def reports(root=ROOT):
    file = root / "annual.json"
    payload = decode(file.read_bytes()) if file.exists() else EMPTY
    original = json.loads(Path("src/reports.json").read_text())
    published = {
        r["id"]: r | {"year": 2025, "scope": "CFS", "end": "20251231"}
        for r in original
        if r["id"] not in payload["removed"]
    }
    for r in payload["rows"]:
        prior = published.get(r["id"])
        if prior and r["year"] < prior["year"]:
            continue
        aliases = prior["aliases"] if prior else []
        if prior and prior["receipt"] == r["receipt"]:
            check(
                prior["employees"] == r["employees"] and prior["salary"] == r["salary"]
            )
            check(all(abs(prior[k] - r[k]) <= 1 for k in ("profit", "sales")))
            r = r | prior
        published[r["id"]] = r | {"aliases": aliases}
    return list(published.values())


def prepare():
    records = reports()
    (ROOT / "filings.json").write_text(encode(records))
    shards = [{} for i in range(64)]
    for r in records:
        norm = re.sub(
            r"주식회사|\(주\)|\s", "", unicodedata.normalize("NFKC", r["name"])
        ).lower()
        for i in range(len(norm) - 1):
            k = (ord(norm[i]) * 31 + ord(norm[i + 1])) % 64
            shards[k][r["id"]] = {x: r[x] for x in ("id", "name", "salary", "year")}
    for i, shard in enumerate(shards):
        (ROOT / f"filing-{i}.json").write_text(encode(list(shard.values())))
    print("public disclosures", len(records))


if __name__ == "__main__":
    import sys

    if "--install" in sys.argv:
        install()
    else:
        prepare()
