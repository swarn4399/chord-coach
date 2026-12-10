#!/usr/bin/env python3
"""Downloads BTC's pretrained checkpoints and demo audio into vendor/btc/assets/.

These can't be committed (CLAUDE.md: no audio files in git; the checkpoints exceed
pre-commit's large-file guard anyway - see vendor/btc/VENDORED.md), so they're fetched
on demand from the upstream repo's raw file content instead. Run via `make
fetch-btc-assets`. Safe to re-run: skips any file already present.
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "vendor" / "btc" / "assets"

BASE_URL = "https://raw.githubusercontent.com/jayg996/BTC-ISMIR19/master"
ASSETS = [
    "test/btc_model.pt",
    "test/btc_model_large_voca.pt",
    "test/example.mp3",
]


def _dest_name(remote_path: str) -> str:
    # Upstream keeps these under test/; we keep them flat under assets/.
    return remote_path.rsplit("/", 1)[-1]


def main() -> int:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    for remote_path in ASSETS:
        dest = ASSETS_DIR / _dest_name(remote_path)
        if dest.exists():
            print(f"Already have {dest.relative_to(REPO_ROOT).as_posix()}, skipping.")
            continue

        url = f"{BASE_URL}/{remote_path}"
        print(f"Fetching {url} -> {dest.relative_to(REPO_ROOT).as_posix()}")
        try:
            urllib.request.urlretrieve(url, dest)
        except OSError as exc:
            print(f"Failed to fetch {url}: {exc}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
