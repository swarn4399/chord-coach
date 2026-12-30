"""The analysis pipeline: audio -> Detailed `ChordEvent` sequence and the beats under it.

The one place that chains a chord model, beat tracking and `segment()` together, so the
CLI and the server run exactly the same steps (ADR-0032). A layer beside `library`: it
may use `models`, `analysis` and `core`, and only the adapters (`server`, `cli`) use it.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from engine.analysis.beats import detect_beats
from engine.analysis.segment import segment
from engine.analysis.tone import correct_tone
from engine.core.types import ChordEvent
from engine.models.base import ChordModel

_BEAT_TRACKING_SAMPLE_RATE_HZ = 22050


@dataclass(frozen=True)
class Chart:
    """The Detailed chord sequence, and the beats it was segmented on.

    The beats aren't part of the contract: they're kept for `find_sections` (ADR-0045).
    """

    events: tuple[ChordEvent, ...]
    beat_times: tuple[float, ...]


def analyze(audio: Path, model: ChordModel) -> Chart:
    """The chart for an audio file."""
    frame_probs = model.predict(audio)
    samples, sample_rate_hz = librosa.load(audio, sr=_BEAT_TRACKING_SAMPLE_RATE_HZ, mono=True)
    beat_times = detect_beats(samples, int(sample_rate_hz))
    return Chart(segment(frame_probs, beat_times), beat_times)


def analyze_samples(samples: NDArray[np.float32], sample_rate_hz: int, model: ChordModel) -> Chart:
    """The chart for a mic recording's mono samples, all of it or what there is so far.

    Its tone is corrected for the speaker and mic first (ADR-0063). Models read a file, so
    the samples then go through a temporary float32 WAV, which keeps them exact, and the
    same `analyze` as a file (ADR-0042).
    """
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / "samples.wav"
        sf.write(audio, correct_tone(samples, sample_rate_hz), sample_rate_hz, subtype="FLOAT")
        return analyze(audio, model)
