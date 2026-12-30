"""Downloads the Rock Corpus into eval/data/rock-corpus/ (ADR-0064).

"A Corpus Study of Rock Music", version 2.1, by Trevor de Clercq and David Temperley,
CC BY 4.0 (rockcorpus.midside.com): each author's harmonic analysis of 200 songs, and the
songs' barline times. Run via `make fetch-rock-corpus`; it does nothing once it's there.
"""

from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Final

from eval.download import download
from eval.songs import DATA_DIR

ROCK_DIR: Final = DATA_DIR / "rock-corpus"

_URL: Final = "https://rockcorpus.midside.com/versions/rock_corpus_v2-1.zip"
_CHECKSUM: Final = "sha256:0869d2ca40274ae3c67fc9bbacd9a6b81802ed001445ec68ba72bdc80d01285a"


def main() -> int:
    if ROCK_DIR.is_dir():
        print("Rock Corpus: already present, skipping.")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "rock_corpus.zip"
        if not download(_URL, archive, _CHECKSUM):
            return 1
        ROCK_DIR.mkdir(parents=True)
        with zipfile.ZipFile(archive) as files:
            for name in files.namelist():
                path = PurePosixPath(name)
                if path.parts[0] != "__MACOSX" and path.suffix in (".har", ".tim"):
                    (ROCK_DIR / path.name).write_bytes(files.read(name))
    print(f"Rock Corpus: extracted into {ROCK_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
