#!/usr/bin/env python3
"""Downloads Sonic Annotator 1.7 (win64) into vendor/sonic-annotator/ for ChordinoModel.

Fetched rather than committed: it's a GPL-2.0 binary build with its Qt runtime (ADR-0028).
The Chordino plugin itself (nnls-chroma.dll) comes from the Vamp Plugin Pack installer,
not from here. Run via `make fetch-chordino`. Safe to re-run: skips if already present.
"""

from __future__ import annotations

import hashlib
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEST_DIR = REPO_ROOT / "vendor" / "sonic-annotator"

URL = (
    "https://github.com/sonic-visualiser/sonic-annotator/releases/download/"
    "sonic-annotator-1.7/sonic-annotator-1.7-win64.zip"
)
SHA256 = "c40717e029210cf1e1c97bc7dadea00cf4386327e67fdf9ca66027a91ea26693"


def main() -> int:
    if (DEST_DIR / "sonic-annotator.exe").is_file():
        print("Sonic Annotator already present, skipping.")
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "sonic-annotator.zip"
        print(f"Fetching {URL}")
        try:
            urllib.request.urlretrieve(URL, archive)
        except OSError as exc:
            print(f"Failed to fetch {URL}: {exc}", file=sys.stderr)
            return 1
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        if digest != SHA256:
            print(f"Checksum mismatch: expected {SHA256}, got {digest}", file=sys.stderr)
            return 1
        DEST_DIR.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive) as zf:
            # One flat folder; its entries use backslash separators, so the platform
            # decides whether zipfile already turned them into "/" - split on both.
            for entry in zf.infolist():
                name = entry.filename.replace("\\", "/").rsplit("/", 1)[-1]
                if name:
                    (DEST_DIR / name).write_bytes(zf.read(entry))

    print(f"Extracted Sonic Annotator into {DEST_DIR.relative_to(REPO_ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
