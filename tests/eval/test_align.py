"""Lining a recording up with its file (ADR-0048), on synthetic audio with known shifts."""

from __future__ import annotations

import numpy as np
import pytest
from numpy.typing import NDArray

from eval.align import AlignmentError, find_offset

SR = 22050


def _song(seed: int, seconds: int = 30) -> NDArray[np.float32]:
    """Decaying tones at random moments: hits with no regular beat, so one true match."""
    rng = np.random.default_rng(seed)
    out = np.zeros(seconds * SR, np.float32)
    t = np.arange(int(0.3 * SR)) / SR
    for start in rng.uniform(0, seconds - 0.4, seconds * 3):
        tone = np.sin(2 * np.pi * rng.uniform(100, 1000) * t) * np.exp(-t * 12)
        i = int(start * SR)
        out[i : i + len(t)] += (tone * rng.uniform(0.3, 1)).astype(np.float32)
    return out


def _steady_beat(seconds: int = 30, beat: float = 0.4) -> NDArray[np.float32]:
    """The same four-hit bar over and over, played by a human: each hit ~15 ms early or late
    and a little louder or softer. Shifts of a whole bar match almost as well."""
    rng = np.random.default_rng(1)
    out = np.zeros(seconds * SR, np.float32)
    t = np.arange(int(0.25 * SR)) / SR
    bar = [rng.uniform(100, 800) for _ in range(4)]
    for k in range(int((seconds - 0.5) / beat)):
        tone = np.sin(2 * np.pi * bar[k % 4] * t) * np.exp(-t * 15) * rng.uniform(0.6, 1)
        i = int((0.1 + k * beat + rng.normal(0, 0.015)) * SR)
        out[i : i + len(t)] += tone.astype(np.float32)
    return out


def _through_a_room(samples: NDArray[np.float32]) -> NDArray[np.float32]:
    """Quieter, duller, with two echoes and background noise."""
    out = np.convolve(0.2 * samples, np.ones(8) / 8, mode="same")
    for delay, gain in ((0.03, 0.5), (0.07, 0.3)):
        d = int(delay * SR)
        out[d:] += gain * out[:-d]
    return (out + np.random.default_rng(0).normal(0, 0.01, len(out))).astype(np.float32)


def _starting_at(song: NDArray[np.float32], seconds: float) -> NDArray[np.float32]:
    """The song as a recording starting `seconds` in (negative: silence before it)."""
    if seconds >= 0:
        return song[round(seconds * SR) :]
    return np.concatenate([np.zeros(round(-seconds * SR), np.float32), song])


@pytest.mark.parametrize("shift", [2.37, -1.5])
def test_finds_the_offset_through_a_room(shift: float) -> None:
    song = _song(1)

    alignment = find_offset(_through_a_room(_starting_at(song, shift)), song, SR)

    assert alignment.offset == pytest.approx(shift, abs=0.01)
    assert alignment.clarity > 5


def test_a_steady_beat_still_lines_up() -> None:
    song = _steady_beat()

    alignment = find_offset(_through_a_room(_starting_at(song, 2.37)), song, SR)

    assert alignment.offset == pytest.approx(2.37, abs=0.01)
    # As close a call as I Saw Her Standing There's (ADR-0048): clear enough, only just.
    assert alignment.clarity < 1.5


def test_refines_the_offset_below_one_step() -> None:
    song = _song(1)
    shift = 2.3755  # 0.4 of a 11.6 ms step past a whole step

    alignment = find_offset(_starting_at(song, shift), song, SR)

    assert alignment.offset == pytest.approx(shift, abs=0.002)


def test_a_different_song_has_no_clear_match() -> None:
    with pytest.raises(AlignmentError, match="no clear match"):
        find_offset(_through_a_room(_song(3)[5 * SR :]), _song(1), SR)


def test_a_version_with_a_cut_fails_the_halves_check() -> None:
    song = _song(1)
    edit = np.concatenate([song[2 * SR : 16 * SR], song[int(16.5 * SR) :]])

    with pytest.raises(AlignmentError, match="halves disagree"):
        find_offset(_through_a_room(edit), song, SR)


def test_a_recording_at_a_different_speed_fails_the_halves_check() -> None:
    song = _song(1)
    recording = _starting_at(song, 2.0)
    faster = np.interp(
        np.arange(0, len(recording) - 1, 1.004), np.arange(len(recording)), recording
    )

    with pytest.raises(AlignmentError, match="halves disagree"):
        find_offset(faster.astype(np.float32), song, SR)
