"""`correct_tone`: a recording's average tone, matched to a typical song's (ADR-0063)."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from engine.analysis.tone import MIN_SECONDS, TYPICAL_PROFILE_DB, correct_tone, tone_profile

RATE = 22050
# Neighbouring half octaves overlap, so a steep fall in the bass isn't undone exactly.
CLOSE_DB = 4


def _noise(seconds: float) -> NDArray[np.float32]:
    size = int(seconds * RATE)
    return (0.05 * np.random.default_rng(0).standard_normal(size)).astype(np.float32)


def _through_a_small_speaker(samples: NDArray[np.float32]) -> NDArray[np.float32]:
    """Quieter, and with the bass falling away below 500 Hz."""
    frequencies = np.fft.rfftfreq(len(samples), 1 / RATE)
    gain = 0.3 * np.minimum(frequencies / 500, 1.0)
    return np.fft.irfft(np.fft.rfft(samples) * gain, len(samples)).astype(np.float32)


def test_a_thin_recording_gets_a_typical_songs_tone() -> None:
    recording = _through_a_small_speaker(_noise(30))
    before = np.abs(tone_profile(recording, RATE) - TYPICAL_PROFILE_DB)

    corrected = correct_tone(recording, RATE)

    after = np.abs(tone_profile(corrected, RATE) - TYPICAL_PROFILE_DB)
    assert before.max() > 20
    assert after.max() < CLOSE_DB


def test_the_same_music_through_two_setups_ends_up_sounding_alike() -> None:
    music = _noise(30)

    plain = tone_profile(correct_tone(music, RATE), RATE)
    thin = tone_profile(correct_tone(_through_a_small_speaker(music), RATE), RATE)

    assert np.abs(plain - thin).max() < CLOSE_DB


def test_notes_keep_their_place_in_time() -> None:
    recording = np.zeros(30 * RATE, dtype=np.float32)
    recording[10 * RATE] = 0.5

    corrected = correct_tone(recording, RATE)

    assert np.argmax(np.abs(corrected)) == 10 * RATE
    assert len(corrected) == len(recording)


def test_a_recording_too_short_to_judge_is_left_alone() -> None:
    long_enough = _noise(MIN_SECONDS)
    short = long_enough[:-1]

    assert correct_tone(short, RATE) is short
    assert not np.array_equal(correct_tone(long_enough, RATE), long_enough)


def test_silence_stays_silent() -> None:
    silence = np.zeros(30 * RATE, dtype=np.float32)

    np.testing.assert_array_equal(correct_tone(silence, RATE), silence)
