"""Strict public dataset contract shared by the collector, relay and Pages."""

import json
import os
from datetime import date, datetime
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

FIELDS = {"outline", "affiliate", "subsidiary", "status", "pension"}


def validate(data):
    if not isinstance(data, dict) or data.keys() != FIELDS | {"asof", "matched"}:
        raise ValueError("unexpected fields")
    if (
        type(data["asof"]) is not str
        or date.fromisoformat(data["asof"]).isoformat() != data["asof"]
        or date.fromisoformat(data["asof"])
        > datetime.now(ZoneInfo("Asia/Seoul")).date()
    ):
        raise ValueError("invalid date")
    if (
        type(data["matched"]) is not int
        or data["matched"] != 4
        or any(
            type(data[k]) is not int or not 30 <= data[k] < 100000000 for k in FIELDS
        )
    ):
        raise ValueError("invalid counts")
    return data


def accept(candidate, previous):
    if previous is not None:
        validate(previous)
    if candidate is None:
        return previous
    validate(candidate)
    if previous and candidate["asof"] < previous["asof"]:
        raise ValueError("stale")
    return candidate


if __name__ == "__main__":
    name = "coverage.json"
    raw = os.getenv("FIRMDEX_COVERAGE", "")
    if len(raw) > 512:
        raise SystemExit("oversize")
    previous = None
    from urllib.error import HTTPError

    try:
        with urlopen("https://firmdex.seorilabs.com/data/" + name, timeout=30) as r:
            previous = json.loads(r.read(513))
    except HTTPError as e:
        if e.code != 404:
            raise
    result = accept(json.loads(raw) if raw else None, previous)
    if result:
        Path("static/data", name).write_text(
            json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
        )
