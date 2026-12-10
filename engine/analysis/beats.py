"""Pure beat tracking: audio samples in, beat timestamps out.

Uses librosa's dynamic-programming beat tracker, not madmom's RNN+DBN one - see
ADR-0024 for the full investigation (madmom needs a C++ compiler and, even once
built, hits a Python 3.10+ incompatibility too large to patch as a side effect of
this task). Revisit if real evidence says beat-tracking quality is a bottleneck.

Takes an in-memory signal, not a file path: reading the audio file is I/O and belongs
to whatever layer calls this (CLAUDE.md's architecture rules) - this stays pure.
"""

from __future__ import annotations

import librosa
import numpy as np


def detect_beats(samples: np.ndarray, sample_rate_hz: int) -> tuple[float, ...]:
    """Beat timestamps (seconds) for a mono audio signal."""
    _tempo, beat_frames = librosa.beat.beat_track(y=samples, sr=sample_rate_hz, units="frames")
    beat_times = librosa.frames_to_time(beat_frames, sr=sample_rate_hz)
    return tuple(float(t) for t in beat_times)
