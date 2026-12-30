"""Download the source files named in config/sources.yaml into data/raw and check their SHA-256.   Usage: python scripts/fetch_data.py"""
import hashlib
import os
import shutil
import sys
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).parent.parent
RAW = Path(os.environ.get("PROOFLINE_RAW", ROOT / "data" / "raw"))


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(s):
    """Returns True when the file on disk is the version this project was checked against."""
    path = RAW / s["file"]
    if path.exists():
        same = digest(path) == s["sha256"]
        print(f"{s['file']}: already here, {'fingerprint matches' if same else 'but it DIFFERS from the checked version. Move it away to download again'}")
        return same
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    print(f"{s['file']}: downloading from {s['link']}", flush=True)
    with urllib.request.urlopen(s["download"], timeout=60) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    same = digest(part) == s["sha256"]
    part.replace(path)
    print("  done, fingerprint matches" if same else "  done, but the publisher has CHANGED this file. Counts and tests may differ")
    return same


if __name__ == "__main__":
    sources = yaml.safe_load((ROOT / "config" / "sources.yaml").read_text(encoding="utf-8")).values()
    sys.exit(0 if all([fetch(s) for s in sources]) else 1)
