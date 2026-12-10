"""ChordinoModel: Sonic Annotator's CSV -> FrameProbs, plus a real run when installed."""

from __future__ import annotations

import collections
import wave
from pathlib import Path

import numpy as np
import pytest

from engine.models.chordino import SONIC_ANNOTATOR, ChordinoModel, frame_probs_from_csv

# Real Sonic Annotator output (trimmed): the first row names the file, later rows don't.
CSV_TEXT = (
    '"song.mp3",0.000000000,"N"\n'
    ',0.046439909,"C"\n'
    ',1.718276644,"G"\n'
    ',3.343673469,"A:min"\n'
    ',5.061950113,"C"\n'
    ',7.500000000,"N"\n'
)


def test_frame_probs_from_csv_one_hot_per_change_point() -> None:
    frame_probs = frame_probs_from_csv(CSV_TEXT, model_name="chordino")

    assert frame_probs.frame_times == (0.0, 0.046439909, 1.718276644, 3.343673469, 5.061950113, 7.5)
    assert frame_probs.vocabulary == ("A:min", "C", "G", "N")
    best = [frame_probs.vocabulary[row.index(1.0)] for row in frame_probs.probabilities]
    assert best == ["N", "C", "G", "A:min", "C", "N"]
    assert all(sum(row) == 1.0 for row in frame_probs.probabilities)


def test_missing_sonic_annotator_names_the_fix(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="make fetch-chordino"):
        ChordinoModel(sonic_annotator=tmp_path / "nope.exe")


def test_predict_on_a_c_major_tone(tmp_path: Path) -> None:
    if not SONIC_ANNOTATOR.is_file():
        pytest.skip("Sonic Annotator not present - run `make fetch-chordino` first.")
    sample_rate_hz = 44100
    t = np.arange(8 * sample_rate_hz) / sample_rate_hz
    tone = 0.6 * np.sin(2 * np.pi * 130.81 * t) + sum(
        0.15 * np.sin(2 * np.pi * f * t) for f in (261.63, 329.63, 392.00)
    )
    path = tmp_path / "c_major.wav"
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate_hz)
        wav_file.writeframes((np.clip(tone, -1, 1) * 32767).astype(np.int16).tobytes())

    frame_probs = ChordinoModel().predict(path)

    labels = [frame_probs.vocabulary[row.index(1.0)] for row in frame_probs.probabilities]
    chords = collections.Counter(label for label in labels if label != "N")
    assert chords.most_common(1)[0][0].split(":")[0].split("/")[0] == "C"
