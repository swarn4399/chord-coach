"""The `chord-coach analyze` CLI, wired to a fake model so no checkpoint is needed."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np
import pytest

from engine import cli
from engine.core.types import ChordEvent, FrameProbs


def _event(
    start: float, end: float, root: int, quality: str, *, passing: bool = False
) -> ChordEvent:
    return ChordEvent(
        start_time=start, end_time=end, root_pitch_class=root, quality=quality, is_passing=passing
    )


def test_format_chart_lines() -> None:
    events = [
        _event(4.2, 8.0, 9, "min7"),
        _event(8.0, 8.5, 7, "maj", passing=True),
        _event(65.25, 70.0, 5, "maj7"),
    ]

    assert cli.format_chart(events).splitlines() == [
        "0:04.2  Am7",
        "0:08.0  G  (passing)",
        "1:05.2  Fmaj7",
    ]


class _FakeModel:
    name = "fake"

    def predict(self, audio_path: Path) -> FrameProbs:
        # 0-2s Cmaj7, 2-4s Am: Simple keeps both; one frame per second.
        labels = ["C:maj7", "C:maj7", "A:min", "A:min", "N"]
        vocabulary = ("A:min", "C:maj7", "N")
        return FrameProbs(
            model_name=self.name,
            frame_times=(0.0, 1.0, 2.0, 3.0, 4.0),
            vocabulary=vocabulary,
            probabilities=tuple(
                tuple(1.0 if v == label else 0.0 for v in vocabulary) for label in labels
            ),
        )


@pytest.fixture
def silent_wav(tmp_path: Path) -> Path:
    path = tmp_path / "song.wav"
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(22050)
        wav_file.writeframes(np.zeros(5 * 22050, dtype=np.int16).tobytes())
    return path


def test_analyze_prints_the_chart(
    silent_wav: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "load_model", lambda name: _FakeModel())

    assert cli.main(["analyze", str(silent_wav)]) == 0

    assert capsys.readouterr().out.splitlines() == ["0:00.0  Cmaj7", "0:02.0  Am"]


def test_analyze_rejects_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        cli.main(["analyze", str(tmp_path / "nope.mp3")])
