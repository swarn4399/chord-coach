"""The RWC songs and chords: unpacking them, and the report's error (ADR-0064)."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from eval.download import download
from eval.fetch_rwc import extract_numbered
from eval.rwc import standard_error


def test_songs_and_chords_are_extracted_under_the_same_number(tmp_path: Path) -> None:
    archive = tmp_path / "files.zip"
    with zipfile.ZipFile(archive, "w") as files:
        files.writestr("RWC-P/RWC_P007.wav", b"audio")
        files.writestr("Chord-Annotations-4b0/RWC_Pop_Chords/N007-M01-T07.lab", b"chords")
        files.writestr("Chord-Annotations-4b0/RWC_Pop_Chords/N007-M01-T07.svl", b"other")
        files.writestr("Chord-Annotations-4b0/README.txt", b"other")

    assert extract_numbered(archive, tmp_path) == 2

    assert (tmp_path / "007.wav").read_bytes() == b"audio"
    assert (tmp_path / "007.lab").read_bytes() == b"chords"


def test_a_download_must_match_its_checksum(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.write_bytes(b"abc")
    md5 = "900150983cd24fb0d6963f7d28e17f72"

    assert download(source.as_uri(), tmp_path / "good", f"md5:{md5}")
    assert not download(source.as_uri(), tmp_path / "bad", "md5:0")
    assert not download((tmp_path / "missing").as_uri(), tmp_path / "none", f"md5:{md5}")


def test_the_standard_error_shrinks_with_more_songs() -> None:
    assert standard_error([0.0, 1.0]) == pytest.approx(0.5)
    assert standard_error([0.0, 1.0] * 50) < 0.06
