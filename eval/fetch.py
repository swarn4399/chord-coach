"""Downloads the Isophonics Beatles annotations for the eval set into eval/data/.

Fetched rather than committed: the archive carries no licence terms (ADR-0027). Only
the eval set's chord .lab files are extracted. Run via `make fetch-eval-annotations`;
safe to re-run.
"""

from __future__ import annotations

import hashlib
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path
from typing import Final

from eval.songs import ANNOTATIONS_DIR, SONGS

ARCHIVE_URL: Final = "http://isophonics.net/files/annotations/The%20Beatles%20Annotations.tar.gz"
ARCHIVE_SHA256: Final = "e642f7f999c1df791326358050ce6cbb99684137c1d9cdd3e89dae6e87c81fdc"


def main() -> int:
    if all(song.annotation_path.is_file() for song in SONGS):
        print("Eval annotations already present, skipping.")
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "beatles.tar.gz"
        print(f"Fetching {ARCHIVE_URL}")
        try:
            urllib.request.urlretrieve(ARCHIVE_URL, archive)
        except OSError as exc:
            print(f"Failed to fetch {ARCHIVE_URL}: {exc}", file=sys.stderr)
            return 1
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        if digest != ARCHIVE_SHA256:
            print(f"Checksum mismatch: expected {ARCHIVE_SHA256}, got {digest}", file=sys.stderr)
            return 1
        with tarfile.open(archive) as tar:
            members = [tar.getmember(song.lab_path) for song in SONGS]
            tar.extractall(ANNOTATIONS_DIR, members=members, filter="data")

    print(f"Extracted {len(SONGS)} annotations into {ANNOTATIONS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
