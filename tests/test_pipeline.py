"""`pipeline.analyze_samples`: samples reach the model exactly, through a temporary WAV."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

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

    events = analyze_samples(samples, 22050, model)

    assert model.samples is not None
    np.testing.assert_array_equal(model.samples, samples)
    assert [event.root_pitch_class for event in events] == [0]
