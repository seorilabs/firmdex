"""Encrypted immutable objects and a last-written recovery manifest."""

import hashlib
import json
import re
import sqlite3
import subprocess
import tempfile
from pathlib import Path

from collector import check, checksum, encode
from publication import validate


def encrypt(src, dest):
    temp = dest.with_suffix(".partial")
    temp.unlink(missing_ok=True)
    subprocess.run(["age", "-R", "/auth/recipient", "-o", temp, src], check=True)
    temp.replace(dest)


def snapshot(store, summary, today):
    if summary is not None:
        validate(summary)
    out = store.root / "out"
    out.mkdir(exist_ok=True)
    objects = out / "objects"
    objects.mkdir(exist_ok=True)
    stamp = today.isoformat()
    with tempfile.TemporaryDirectory(dir=store.root) as tmp:
        index = Path(tmp) / "index.sqlite"
        db = sqlite3.connect(index)
        try:
            store.db.backup(db)
            refs = list(db.execute("SELECT path,sha FROM files ORDER BY path"))
        finally:
            db.close()
        entries = {}
        for name, sha in refs + [("index.sqlite", checksum(index))]:
            src = index if name == "index.sqlite" else store.parts / name
            check(checksum(src) == sha)
            obj = objects / (sha + ".age")
            if not obj.exists():
                encrypt(src, obj)
            entries[name] = [sha, checksum(obj)]
        meta = {"stamp": stamp, "summary": summary, "files": entries}
        if getattr(store, "annual_hash", None) and summary:
            meta["annual"] = store.annual_hash
        manifest = Path(tmp) / "manifest.json"
        manifest.write_text(encode(meta))
        dest = out / (stamp + ".age")
        encrypt(manifest, dest)
        ready = Path(tmp) / "ready"
        ready.write_text(checksum(dest))
        ready.replace(out / (stamp + ".ready"))


def decrypt(src, dest, identity, age):
    subprocess.run([age, "-d", "-i", identity, "-o", dest, src], check=True)


def read_manifest(src, identity, age):
    with tempfile.TemporaryDirectory() as tmp:
        plain = Path(tmp) / "manifest"
        decrypt(src, plain, identity, age)
        data = json.loads(plain.read_text())
    check(data["stamp"] == src.stem)
    if data["summary"] is not None:
        validate(data["summary"])
    check("index.sqlite" in data["files"])
    for name, (sha, cipher) in data["files"].items():
        check(name == "index.sqlite" or re.fullmatch(r"[a-z0-9-]+\.parquet", name))
        check(all(re.fullmatch("[0-9a-f]{64}", x) for x in [sha, cipher]))
    return data


def restore(meta, objects, identity, age):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, (sha, cipher) in meta["files"].items():
            obj = objects / (sha + ".age")
            check(checksum(obj) == cipher)
            decrypt(obj, root / name, identity, age)
            check(checksum(root / name) == sha)
        db = sqlite3.connect(root / "index.sqlite")
        try:
            check(db.execute("PRAGMA integrity_check").fetchone() == ("ok",))
            check(
                dict(db.execute("SELECT path,sha FROM files"))
                == {n: s for n, (s, c) in meta["files"].items() if n != "index.sqlite"}
            )
        finally:
            db.close()
    return hashlib.sha256(encode(meta).encode()).hexdigest()
