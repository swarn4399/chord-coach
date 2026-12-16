"""The analysis pipeline: audio -> Detailed `ChordEvent` sequence.

The one place that chains a chord model, beat tracking and `segment()` together, so the
CLI and the server run exactly the same steps (ADR-0032). A layer beside `library`: it
may use `models`, `analysis` and `core`, and only the adapters (`server`, `cli`) use it.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from numpy.typing import NDArray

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


def analyze_samples(
    samples: NDArray[np.float32], sample_rate_hz: int, model: ChordModel
) -> tuple[ChordEvent, ...]:
    """The Detailed chord sequence for mono samples, such as a recording so far.

    Models read a file, so the samples go through a temporary float32 WAV, which keeps
    them exact, and then the same `analyze` as a file (ADR-0042).
    """
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / "samples.wav"
        sf.write(audio, samples, sample_rate_hz, subtype="FLOAT")
        return analyze(audio, model)
