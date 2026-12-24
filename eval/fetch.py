"""Downloads the Isophonics annotations the evals use into eval/data/isophonics/.

Fetched rather than committed: the archives carry no licence terms (ADR-0027). From
each archive, every chord and key .lab is extracted: the Beatles chords for `make eval`'s
10 songs (ADR-0027), and the chords and keys of all 206 Beatles, Queen and Carole King
songs for `make eval-key` (ADR-0057). Run via `make fetch-eval-annotations`; an archive
already extracted is skipped, so it's safe to re-run.
"""

from __future__ import annotations

import hashlib
import sys
import tarfile
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from eval.songs import ANNOTATIONS_DIR

_BASE_URL: Final = "https://isophonics.net/files/annotations"


@dataclass(frozen=True)
class Archive:
    artist: str  # the folder its .lab files sit under, below chordlab/ and keylab/
    url: str
    sha256: str


ARCHIVES: Final = (
    Archive(
        "The Beatles",
        f"{_BASE_URL}/The%20Beatles%20Annotations.tar.gz",
        "e642f7f999c1df791326358050ce6cbb99684137c1d9cdd3e89dae6e87c81fdc",
    ),
    Archive(
        "Queen",
        f"{_BASE_URL}/Queen%20Annotations.tar.gz",
        "0e96352f3ee220657bd408c57a08eb3bdc2b7fe48268e9b51bd81f554729c1a0",
    ),
    Archive(
        "Carole King",
        f"{_BASE_URL}/Carole%20King%20Annotations.tar.gz",
        "79f1e94dc682fdc5a686df4d2c9320ee172c88524042072d0f62ee6bb04b1d3c",
    ),
)


def main() -> int:
    for archive in ARCHIVES:
        if (ANNOTATIONS_DIR / "keylab" / archive.artist).is_dir():
            print(f"{archive.artist}: already present, skipping.")
            continue
        if not _fetch(archive):
            return 1
    return 0


def _fetch(archive: Archive) -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "annotations.tar.gz"
        print(f"Fetching {archive.url}")
        try:
            urllib.request.urlretrieve(archive.url, path)
        except OSError as exc:
            print(f"Failed to fetch {archive.url}: {exc}", file=sys.stderr)
            return False
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != archive.sha256:
            print(f"Checksum mismatch: expected {archive.sha256}, got {digest}", file=sys.stderr)
            return False
        with tarfile.open(path) as tar:
            members = [
                member
                for member in tar.getmembers()
                if member.isfile()
                and member.name.endswith(".lab")
                and member.name.startswith(("chordlab/", "keylab/"))
            ]
            tar.extractall(ANNOTATIONS_DIR, members=members, filter="data")
    print(f"{archive.artist}: extracted {len(members)} annotations into {ANNOTATIONS_DIR}")
    return True


if __name__ == "__main__":
    raise SystemExit(main())
