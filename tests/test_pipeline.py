"""`pipeline.analyze_samples`: samples reach the model through a temporary WAV, exactly but
for their tone correction, and the chart keeps the beats it was segmented on."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from numpy.typing import NDArray

from engine import pipeline
from engine.analysis.tone import correct_tone
from engine.core.types import FrameProbs
from engine.pipeline import analyze_samples


class _ReadingModel:
    """Keeps the samples of the file it's given and labels it all "C"."""

    name = "reading"

    def __init__(self) -> None:
        self.samples: NDArray[np.float32] | None = None

    def predict(self, audio_path: Path) -> FrameProbs:
        samples, _rate = sf.read(audio_path, dtype="float32")
        self.samples = np.asarray(samples, dtype=np.float32)
        return FrameProbs(
            model_name=self.name,
            frame_times=(0.0, 0.5),
            vocabulary=("N", "C"),
            probabilities=((0.1, 0.9), (0.1, 0.9)),
        )


def test_the_model_gets_exactly_the_samples_given() -> None:
    samples = np.random.default_rng(0).uniform(-1, 1, 22050).astype(np.float32)
    model = _ReadingModel()

    chart = analyze_samples(samples, 22050, model)

    assert model.samples is not None
    np.testing.assert_array_equal(model.samples, samples)
    assert [event.root_pitch_class for event in chart.events] == [0]


def test_the_model_gets_a_long_recording_with_its_tone_corrected() -> None:
    samples = np.random.default_rng(0).uniform(-0.01, 0.01, 21 * 22050).astype(np.float32)
    model = _ReadingModel()

    analyze_samples(samples, 22050, model)

    assert model.samples is not None
    np.testing.assert_array_equal(model.samples, correct_tone(samples, 22050))
    assert not np.array_equal(model.samples, samples)


def test_the_chart_keeps_its_beats(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pipeline, "detect_beats", lambda _samples, _rate: (0.25, 0.75))

    chart = analyze_samples(np.zeros(22050, dtype=np.float32), 22050, _ReadingModel())

    assert chart.beat_times == (0.25, 0.75)
