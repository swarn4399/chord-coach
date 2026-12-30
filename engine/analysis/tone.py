"""Pure tone correction: a mic recording's overall tone, matched to a typical song's.

A speaker and a laptop mic lose most of the bass, and BTC, trained on full-sounding files,
then hears 7ths nobody played (ADR-0063). This boosts or cuts each half octave so that the
recording's average level there is a typical song's.
"""

from __future__ import annotations

from typing import Final

import librosa
import numpy as np
from numpy.typing import NDArray

# The tone can't be judged from less: at 5 s, one song's chart fell apart (ADR-0063).
MIN_SECONDS: Final = 20.0

# Half octaves from C1 to C7, the range BTC hears.
_CENTRES_HZ: Final = librosa.note_to_hz("C1") * 2.0 ** (np.arange(13) / 2)
_WIDTH_OCTAVES: Final = 0.5
_LOWEST_HZ: Final = 20.0
_N_FFT: Final = 8192
_SILENCE: Final = 1e-10

# The mean `tone_profile` of the seven songs in eval/data/audio without a mic recording, so
# that `make eval-mic` scores songs this has never seen.
TYPICAL_PROFILE_DB: Final = np.array(
    [29.4, 32.6, 34.7, 35.0, 33.5, 31.4, 29.7, 27.9, 25.9, 23.8, 21.4, 19.2, 16.9]
)


def tone_profile(samples: NDArray[np.float32], sample_rate_hz: int) -> NDArray[np.float64]:
    """The average level (dB) around each half octave from C1 to C7."""
    spectrum = np.abs(librosa.stft(samples, n_fft=_N_FFT, hop_length=_N_FFT // 2)) ** 2
    frequencies = np.fft.rfftfreq(_N_FFT, 1 / sample_rate_hz)
    audible = frequencies >= _LOWEST_HZ
    distance = np.log2(frequencies[audible] / _CENTRES_HZ[:, None])
    weights = np.exp(-0.5 * (distance / _WIDTH_OCTAVES) ** 2)
    weights /= weights.sum(axis=1, keepdims=True)
    power = weights @ spectrum.mean(axis=1)[audible]
    return np.asarray(10 * np.log10(power + _SILENCE), dtype=np.float64)


def correct_tone(samples: NDArray[np.float32], sample_rate_hz: int) -> NDArray[np.float32]:
    """The recording with a typical song's tone, or as it is if under `MIN_SECONDS` long."""
    if len(samples) < MIN_SECONDS * sample_rate_hz:
        return samples
    gains_db = TYPICAL_PROFILE_DB - tone_profile(samples, sample_rate_hz)
    frequencies = np.fft.rfftfreq(len(samples), 1 / sample_rate_hz)
    # Between centres the gain is interpolated; beyond the ends it keeps the end's value.
    positions = np.log2(np.maximum(frequencies, _LOWEST_HZ))
    curve_db = np.interp(positions, np.log2(_CENTRES_HZ), gains_db)
    corrected = np.fft.irfft(np.fft.rfft(samples) * 10 ** (curve_db / 20), len(samples))
    return corrected.astype(np.float32)
