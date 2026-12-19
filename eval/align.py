"""Lining a mic recording up with the file it was played from (`make eval-mic`, ADR-0048).

A recording starts whenever Record was pressed, so its 0 s is somewhere in the track.
Both are turned into onset curves (a value every `HOP / sample rate` ≈ 11.6 ms that jumps
at each hit, strum and note attack), which survive the speaker, the room and the mic far
better than the waveform. Sliding one curve along the other, the shift where they line up
best is the offset, refined below one step by fitting a parabola through the peak.

Two checks keep a bad match from being scored: the best match must stand clearly above
the next best one away from it, and the recording's two halves, aligned on their own,
must agree (a wrong version, a different speed or a glitch makes them disagree).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import librosa
import numpy as np
from numpy.typing import NDArray

HOP: Final = 256

# The best match must be at least this many times the next best one at least
# CLARITY_EXCLUSION_SECONDS away (a peak has some width). This only rules out near-ties:
# a steady beat makes a bar-off shift match almost as well (I Saw Her Standing There
# ~1.4), and it's the halves check that catches a wrong song (ADR-0048).
MIN_CLARITY: Final = 1.2
CLARITY_EXCLUSION_SECONDS: Final = 0.5
# The two halves' offsets may differ by about two steps.
MAX_HALVES_DIFFERENCE_SECONDS: Final = 0.025


class AlignmentError(Exception):
    """The recording can't be trusted to line up with the file."""


@dataclass(frozen=True)
class Alignment:
    offset: float
    """Seconds into the file where the recording starts (negative: it starts before)."""
    clarity: float
    """The best match over the next best one more than 0.5 s away."""
    halves_difference: float
    """Seconds between the offsets the recording's two halves find on their own."""


def find_offset(
    recording: NDArray[np.float32], reference: NDArray[np.float32], sample_rate_hz: int
) -> Alignment:
    """Where `recording` starts in `reference`, both mono at `sample_rate_hz`.

    Raises `AlignmentError` if the match isn't clear or the two halves disagree.
    """
    step = HOP / sample_rate_hz
    rec = _onset_curve(recording, sample_rate_hz)
    ref = _onset_curve(reference, sample_rate_hz)

    lag, clarity = _best_lag(rec, ref, round(CLARITY_EXCLUSION_SECONDS / step))
    if clarity < MIN_CLARITY:
        raise AlignmentError(f"no clear match (clarity {clarity:.2f} < {MIN_CLARITY})")

    half = len(rec) // 2
    first, _ = _best_lag(rec[:half], ref, 1)
    second, _ = _best_lag(rec[half:], ref, 1)
    halves_difference = abs((second - half) - first) * step
    if halves_difference > MAX_HALVES_DIFFERENCE_SECONDS:
        raise AlignmentError(f"the two halves disagree by {halves_difference:.3f} s")

    return Alignment(lag * step, clarity, halves_difference)


def _onset_curve(samples: NDArray[np.float32], sample_rate_hz: int) -> NDArray[np.float64]:
    """The onset strength, scaled to zero mean and unit spread so loudness doesn't count."""
    strength = librosa.onset.onset_strength(y=samples, sr=sample_rate_hz, hop_length=HOP)
    curve: NDArray[np.float64] = np.asarray(strength, dtype=np.float64)
    curve -= curve.mean()
    spread = curve.std()
    return curve / spread if spread > 0 else curve


def _best_lag(
    rec: NDArray[np.float64], ref: NDArray[np.float64], exclusion: int
) -> tuple[float, float]:
    """The refined lag (in steps) where `rec` best matches `ref`, and the match's clarity."""
    lags, values = _cross_correlation(rec, ref)
    peak = int(np.argmax(values))
    others = np.abs(np.arange(len(values)) - peak) > exclusion
    runner_up = values[others].max() if others.any() else 0.0
    clarity = float(values[peak] / runner_up) if runner_up > 0 else float("inf")
    return lags[peak] + _parabola_vertex(values, peak), clarity


def _cross_correlation(
    rec: NDArray[np.float64], ref: NDArray[np.float64]
) -> tuple[NDArray[np.int64], NDArray[np.float64]]:
    """sum(ref[i + lag] * rec[i]) for every lag where the two overlap, via the FFT."""
    size = len(rec) + len(ref) - 1
    spectrum = np.fft.rfft(ref, size) * np.conj(np.fft.rfft(rec, size))
    circular = np.fft.irfft(spectrum, size)
    values = np.concatenate([circular[size - (len(rec) - 1) :], circular[: len(ref)]])
    return np.arange(-(len(rec) - 1), len(ref)), values


def _parabola_vertex(values: NDArray[np.float64], peak: int) -> float:
    """How far the top of a parabola through the peak and its neighbours is from the peak."""
    if peak == 0 or peak == len(values) - 1:
        return 0.0
    left, centre, right = values[peak - 1], values[peak], values[peak + 1]
    curvature = left - 2 * centre + right
    return float(0.5 * (left - right) / curvature) if curvature != 0 else 0.0
