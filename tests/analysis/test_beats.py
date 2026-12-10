from __future__ import annotations

import numpy as np
import pytest

from engine.analysis.beats import detect_beats

SAMPLE_RATE_HZ = 22050


def _click_track(bpm: float, duration_s: float) -> np.ndarray:
    """A clean metronome click track at a fixed tempo - the easiest case for any
    beat tracker, used here just to confirm detect_beats() is wired correctly."""
    interval_s = 60.0 / bpm
    n_samples = int(duration_s * SAMPLE_RATE_HZ)
    signal = np.zeros(n_samples, dtype=np.float64)

    click_duration_s = 0.03
    click_samples = int(click_duration_s * SAMPLE_RATE_HZ)
    envelope = np.exp(-np.linspace(0, 10, click_samples))
    click = np.sin(2 * np.pi * 1000 * np.arange(click_samples) / SAMPLE_RATE_HZ) * envelope

    for click_time in np.arange(0, duration_s, interval_s):
        start = int(click_time * SAMPLE_RATE_HZ)
        end = min(start + click_samples, n_samples)
        signal[start:end] += click[: end - start]
    return signal


def test_detect_beats_on_a_clean_click_track() -> None:
    bpm = 120.0
    signal = _click_track(bpm=bpm, duration_s=10.0)

    beat_times = detect_beats(signal, SAMPLE_RATE_HZ)

    assert len(beat_times) >= 15  # ~20 beats expected over 10s at 120 BPM
    intervals = np.diff(beat_times)
    expected_interval_s = 60.0 / bpm
    assert np.median(intervals) == pytest.approx(expected_interval_s, rel=0.1)
