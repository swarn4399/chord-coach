from __future__ import annotations

from pathlib import Path

import pytest

from eval import songs
from eval.songs import EVAL_DIR, SONGS, baseline_path


def test_btc_keeps_the_original_baseline_file_and_others_get_their_own() -> None:
    assert baseline_path("btc") == EVAL_DIR / "baseline.json"
    assert baseline_path("chordino") == EVAL_DIR / "baseline-chordino.json"


def test_a_mic_recording_is_found_by_song_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(songs, "MIC_DIR", tmp_path)
    help_song, yesterday = SONGS[2], SONGS[3]
    (tmp_path / f"{help_song.id}.wav").write_bytes(b"")

    assert help_song.find_mic_recording() == tmp_path / "help.wav"
    assert yesterday.find_mic_recording() is None
