"""The analysis pipeline: audio file -> Detailed `ChordEvent` sequence.

The one place that chains a chord model, beat tracking and `segment()` together, so the
CLI and the server run exactly the same steps (ADR-0032). A layer beside `library`: it
may use `models`, `analysis` and `core`, and only the adapters (`server`, `cli`) use it.
"""

from __future__ import annotations

from pathlib import Path

import librosa

from engine.analysis.beats import detect_beats
from engine.analysis.segment import segment
from engine.core.types import ChordEvent
from engine.models.base import ChordModel

_BEAT_TRACKING_SAMPLE_RATE_HZ = 22050


def analyze(audio: Path, model: ChordModel) -> tuple[ChordEvent, ...]:
    """The Detailed chord sequence for an audio file."""
    frame_probs = model.predict(audio)
    samples, sample_rate_hz = librosa.load(audio, sr=_BEAT_TRACKING_SAMPLE_RATE_HZ, mono=True)
    return segment(frame_probs, detect_beats(samples, int(sample_rate_hz)))
