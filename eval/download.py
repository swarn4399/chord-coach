"""Downloading an eval archive and checking it is the one we expect."""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path


def download(url: str, path: Path, checksum: str) -> bool:
    """Saves `url` at `path`; False, with the reason printed, if it fails its checksum.

    `checksum` is an algorithm and a hex digest, such as "sha256:0869d2...".
    """
    print(f"Fetching {url}")
    try:
        urllib.request.urlretrieve(url, path)
    except OSError as exc:
        print(f"Failed to fetch {url}: {exc}", file=sys.stderr)
        return False
    algorithm, expected = checksum.split(":")
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, algorithm).hexdigest()
    if digest != expected:
        print(f"Checksum mismatch: expected {expected}, got {digest}", file=sys.stderr)
        return False
    return True
