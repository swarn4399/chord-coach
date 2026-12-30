"""Downloads the RWC Popular Music songs and their chords into eval/data/rwc/ (ADR-0064).

The audio (4.1 GB) is the RWC Music Database's, CC BY-NC 4.0. The chords are NYU MARL's
(github.com/tmc323/Chord-Annotations), which state no licence. Both are fetched, never
committed. Run via `make fetch-rwc`; it does nothing once the songs are there.
"""

from __future__ import annotations

import re
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Final

from eval.download import download
from eval.songs import DATA_DIR

RWC_DIR: Final = DATA_DIR / "rwc"
SONG_COUNT: Final = 100

_AUDIO_URL: Final = "https://zenodo.org/api/records/18656623/files/RWC-P.zip/content"
_AUDIO_CHECKSUM: Final = "md5:960a11a2d7fb603ad0dae8428f53d4f0"
_COMMIT: Final = "4b022ff5a95ff1d9ba1057ea4c982e45484d764f"
_CHORDS_URL: Final = f"https://codeload.github.com/tmc323/Chord-Annotations/zip/{_COMMIT}"


def main() -> int:
    if len(list(RWC_DIR.glob("*.wav"))) == SONG_COUNT:
        print("RWC: already present, skipping.")
        return 0
    RWC_DIR.mkdir(parents=True, exist_ok=True)
    # Beside the songs, not in the system's temporary folder: it needs 4 GB.
    with tempfile.TemporaryDirectory(dir=RWC_DIR) as tmp:
        chords, audio = Path(tmp) / "chords.zip", Path(tmp) / "audio.zip"
        # GitHub doesn't promise the same bytes each time, so the commit pins the chords.
        urllib.request.urlretrieve(_CHORDS_URL, chords)
        if not download(_AUDIO_URL, audio, _AUDIO_CHECKSUM):
            return 1
        extracted = [extract_numbered(path, RWC_DIR) for path in (chords, audio)]
    if extracted != [SONG_COUNT, SONG_COUNT]:
        print(f"Expected {SONG_COUNT} chord files and songs, got {extracted}", file=sys.stderr)
        return 1
    print(f"RWC: extracted {SONG_COUNT} songs and their chords into {RWC_DIR}")
    return 0


def extract_numbered(archive: Path, folder: Path) -> int:
    """Extracts each RWC pop song's file as <song number>.<extension>; how many there were."""
    count = 0
    with zipfile.ZipFile(archive) as files:
        for name in files.namelist():
            match = re.search(r"/(?:RWC_P(\d{3})\.wav|N(\d{3})-M\d+-T\d+\.lab)$", name)
            if match is None:
                continue
            target = folder / f"{match[1] or match[2]}{Path(name).suffix}"
            with files.open(name) as source, target.open("wb") as out:
                while block := source.read(1 << 20):
                    out.write(block)
            count += 1
    return count


if __name__ == "__main__":
    raise SystemExit(main())
