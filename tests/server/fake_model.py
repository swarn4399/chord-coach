"""A fake chord model for `/record`'s tests, so they run in milliseconds, not BTC's seconds."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import soundfile as sf

from engine.core.types import FrameProbs
from engine.server.app import app, record_model


class FakeModel:
    """Labels every half second "C". Records each pass's audio length, can be held
    mid-pass (clear `release`), and raises `error` if one is set."""

    name = "fake"

    def __init__(self) -> None:
        self.seconds: list[float] = []
        self.entered = threading.Event()
        self.release = threading.Event()
        self.release.set()
        self.error: Exception | None = None

    def predict(self, audio_path: Path) -> FrameProbs:
        seconds = float(sf.info(audio_path).duration)
        self.seconds.append(seconds)
        self.entered.set()
        self.release.wait(timeout=10)
        if self.error:
            raise self.error
        frame_times = tuple(float(t) for t in np.arange(0, seconds, 0.5))
        return FrameProbs(
            model_name=self.name,
            frame_times=frame_times,
            vocabulary=("N", "C"),
            probabilities=tuple((0.1, 0.9) for _ in frame_times),
        )


@contextmanager
def fake_model_in_app() -> Iterator[FakeModel]:
    """`/record` analyses with a `FakeModel` inside the `with` block."""
    model = FakeModel()
    app.dependency_overrides[record_model] = lambda: model
    yield model
    app.dependency_overrides.pop(record_model, None)
