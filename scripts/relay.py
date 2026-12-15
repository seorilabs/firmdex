"""Mac pull relay. The cluster never receives a GitHub token or the recovery key."""

import argparse
import fcntl
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from archive import read_manifest, restore
from collector import check, checksum, encode
from publication import accept

HOME = Path.home() / ".local/share/seorilabs/firmdex"
AGE = HOME / "bin/age"
IDENTITY = Path.home() / ".config/seorilabs/firmdex/backup.agekey"
NAS = Path("/Volumes/Data/Backup/firmdex")
KUBE = [
    "kubectl",
    "--context",
    "vzyx-cluster",
    "-n",
    "firmdex",
    "exec",
    "deploy/export",
    "--",
]
TODAY = datetime.now(ZoneInfo("Asia/Seoul")).date()


def mounted():
    fs = subprocess.check_output(["df", "/Volumes/Data"]).splitlines()[-1].split()[0]
    if not fs.lower().endswith(b"@nas1dual/data"):
        raise OSError("backup mount missing")


def retained(stamps):
    ordered = sorted(stamps, reverse=True)
    keep = set(ordered[:7])
    weeks = set()
    for stamp in ordered:
        week = date.fromisoformat(stamp).isocalendar()[:2]
        if week not in weeks and len(weeks) < 4:
            weeks.add(week)
            keep.add(stamp)
    return keep


def save_verified(dest, data, digest):
    check(hashlib.sha256(data).hexdigest() == digest)
    if dest.exists() and checksum(dest) == digest:
        return
    if not dest.exists():
        # Content-addressed objects become usable only after the manifest is verified.
        with dest.open("xb") as output:
            output.write(data)
        check(checksum(dest) == digest)
        return
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
        f.write(data)
    tmp = Path(f.name)
    try:
        check(checksum(tmp) == digest)
        try:
            tmp.replace(dest)
        except OSError:
            # SMB can remove the target before reporting a failed replacement.
            if dest.exists() or not tmp.is_file():
                raise
            tmp.rename(dest)
        check(checksum(dest) == digest)
    finally:
        tmp.unlink(missing_ok=True)


def fetch(names, folder, folder_hashes):
    # No path extraction. Only copy specifically requested, bounded, regular files.
    for i in range(0, len(names), 100):
        group = names[i : i + 100]
        with tempfile.TemporaryFile() as stream:
            subprocess.run(
                [*KUBE, "tar", "-C", "/store/out/objects", "-cf", "-", *group],
                stdout=stream,
                check=True,
                timeout=300,
            )
            stream.seek(0)
            with tarfile.open(fileobj=stream) as archive:
                for item in archive:
                    check(
                        item.isfile()
                        and item.name in group
                        and item.size < 256 * 1024**2
                    )
                    mounted()
                    save_verified(
                        folder / item.name,
                        archive.extractfile(item).read(),
                        folder_hashes[item.name],
                    )
                    group.remove(item.name)
            check(not group)


def copy_day(stamp, expected):
    mounted()
    objects = NAS / "objects"
    dest = NAS / (stamp + ".age")
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / dest.name
        save_verified(
            local,
            subprocess.check_output([*KUBE, "cat", "/store/out/" + dest.name]),
            expected,
        )
        meta = read_manifest(local, IDENTITY, AGE)
        missing = []
        folder_hashes = {}
        for sha, h in meta["files"].values():
            filename = sha + ".age"
            folder_hashes[filename] = h
            if not (objects / filename).is_file() or checksum(objects / filename) != h:
                missing.append(filename)
        fetch(list(dict.fromkeys(missing)), objects, folder_hashes)
        mounted()
        save_verified(dest, local.read_bytes(), expected)
    return meta


def rotate():
    mounted()
    manifests = {
        p.stem: read_manifest(p, IDENTITY, AGE) for p in NAS.glob("????-??-??.age")
    }
    keep = retained(manifests)
    active = {sha for k in keep for sha, h in manifests[k]["files"].values()}
    for key in manifests.keys() - keep:
        mounted()
        (NAS / (key + ".age")).unlink()
        for sha, h in manifests[key]["files"].values():
            obj = NAS / "objects" / (sha + ".age")
            if sha not in active and obj.exists() and checksum(obj) == h:
                obj.unlink()


def annual_export(meta):
    from archive import decrypt
    from annual import result_file
    import sqlite3

    digest = meta["annual"]
    check(re.fullmatch("[a-f0-9]{64}", digest))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, (sha, cipher) in meta["files"].items():
            if name != "index.sqlite" and not name.startswith("dart-"):
                continue
            obj = NAS / "objects" / (sha + ".age")
            check(checksum(obj) == cipher)
            decrypt(obj, root / name, IDENTITY, AGE)
            check(checksum(root / name) == sha)
        db = sqlite3.connect(root / "index.sqlite")
        try:
            check(db.execute("pragma integrity_check").fetchone() == ("ok",))
            data = result_file(db, root)
        finally:
            db.close()
        raw = encode(data).encode()
        check(hashlib.sha256(raw).hexdigest() == digest)
        return raw


def upload_annual(meta):
    raw = annual_export(meta)
    check(len(raw) < 16 * 1024**2)
    with tempfile.TemporaryDirectory() as tmp:
        asset = Path(tmp) / ("annual-" + meta["annual"] + ".json")
        asset.write_bytes(raw)
        cmd = ["gh", "release"]
        args = ["--repo", "seorilabs/firmdex"]
        names = (
            subprocess.check_output(
                cmd
                + [
                    "view",
                    "annual-data",
                    *args,
                    "--json",
                    "assets",
                    "--jq",
                    ".assets[].name",
                ]
            )
            .decode()
            .splitlines()
        )
        if asset.name not in names:
            subprocess.run(
                cmd + ["upload", "annual-data", str(asset), *args], check=True
            )
        print("restored disclosures", len(json.loads(raw)["rows"]))


def run(publish):
    mounted()
    NAS.mkdir(exist_ok=True)
    (NAS / "objects").mkdir(exist_ok=True)
    file = HOME / "relay.json"
    state = json.loads(file.read_text()) if file.exists() else {}
    listing = (
        subprocess.check_output([*KUBE, "ls", "/store/out"], timeout=30)
        .decode()
        .splitlines()
    )
    stamps = sorted(
        n[:-6] for n in listing if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.ready", n)
    )
    check(stamps)
    sent = state.setdefault("sent", {})
    for stamp in stamps:
        if stamp in sent and stamp != stamps[-1]:
            continue
        h = subprocess.check_output(
            [*KUBE, "cat", "/store/out/" + stamp + ".ready"], timeout=30
        ).decode()
        if sent.get(stamp) == h and (NAS / (stamp + ".age")).is_file():
            continue
        copy_day(stamp, h)
        sent[stamp] = h
        print("transferred", stamp)
    last = stamps[-1]
    if TODAY - date.fromisoformat(last) > timedelta(days=1):
        raise OSError("late backup")
    meta = read_manifest(NAS / (last + ".age"), IDENTITY, AGE)
    if state.get("verified") != last[:7] or (
        meta["summary"] and not state.get("complete_restore")
    ):
        print("recovery verified", restore(meta, NAS / "objects", IDENTITY, AGE))
        state["verified"] = last[:7]
        if meta["summary"]:
            state["complete_restore"] = True
    rotate()
    summary = meta["summary"]
    digest = meta.get("annual")
    changed = bool(digest and digest != state.get("annual"))
    if (
        publish
        and summary is not None
        and (summary != state.get("published") or changed)
    ):
        accept(summary, state.get("published"))
        if changed:
            upload_annual(meta)
        subprocess.run(
            [
                "gh",
                "workflow",
                "run",
                "check.yml",
                "--repo",
                "seorilabs/firmdex",
                "--ref",
                "main",
                "-f",
                "coverage=" + encode(summary),
                *(["-f", "annual=" + digest] if digest else []),
            ],
            check=True,
        )
        state["published"] = summary
        if digest:
            state["annual"] = digest
    temp = file.with_suffix(".partial")
    temp.write_text(encode(state))
    temp.replace(file)
    print("backup ready", last)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    with (HOME / "relay.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            run(args.publish)
        except Exception as e:
            print(
                datetime.now().isoformat(),
                "relay error",
                type(e).__name__,
                file=sys.stderr,
            )
            sys.exit(1)
