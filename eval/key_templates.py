"""5.1's key detector, kept as the key eval's comparison row (ADR-0057, ADR-0058).

For each chord, the chords within a window of time around its middle give a 12-note
profile, correlated with the 24 keys' templates (Krumhansl-Schmuckler); the same best
path as the shipped detector (`engine.theory.key.key_path`) turns that into stretches.
The learned chord-in-key model replaced it in task 5.1c.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

import numpy as np

from engine.core.types import KeyStretch
from engine.theory.key import Matrix, NoteSpan, key_columns, key_path

# Albrecht and Shanahan's key profiles, from a corpus of 490 pieces (Music Perception, 2013).
MAJOR: Final = (0.238, 0.006, 0.111, 0.006, 0.137, 0.094, 0.016, 0.214, 0.009, 0.080, 0.008, 0.081)
MINOR: Final = (0.220, 0.006, 0.104, 0.123, 0.019, 0.103, 0.012, 0.214, 0.062, 0.022, 0.061, 0.052)
WINDOW_SECONDS: Final = 30.0
CHANGE_PENALTY: Final = 8.0
DESCRIPTION: Final = "5.1: Albrecht-Shanahan, 30 s window, change penalty 8"


def template_keys(chords: Sequence[NoteSpan]) -> tuple[KeyStretch, ...]:
    """5.1's key stretches for time-ordered chords; empty when none sound."""
    sounding = [chord for chord in chords if chord.notes]
    if not sounding:
        return ()
    seconds = np.array([chord.end_time - chord.start_time for chord in sounding])
    fits = _local_fits(sounding) * seconds[:, np.newaxis]
    return key_path(sounding, fits, CHANGE_PENALTY)


def _local_fits(chords: Sequence[NoteSpan]) -> Matrix:
    """Each chord's window correlated with each key (columns: `key_columns()`)."""
    starts = np.array([chord.start_time for chord in chords])
    ends = np.array([chord.end_time for chord in chords])
    notes = np.zeros((len(chords), 12))
    for row, chord in enumerate(chords):
        notes[row, sorted(chord.notes)] = 1.0
    middles = (starts + ends) / 2
    low = middles[:, np.newaxis] - WINDOW_SECONDS / 2
    high = middles[:, np.newaxis] + WINDOW_SECONDS / 2
    overlap = np.minimum(ends, high) - np.maximum(starts, low)  # rows: judged, columns: judging
    profiles = np.clip(overlap, 0.0, None) @ notes
    weights = {"major": MAJOR, "minor": MINOR}
    keys = np.array([np.roll(weights[k.mode], k.tonic_pitch_class) for k in key_columns()])
    return _standardize(profiles) @ _standardize(keys).T


def _standardize(rows: Matrix) -> Matrix:
    """Rows centred and scaled so a dot product of two is their correlation."""
    centred = rows - rows.mean(axis=1, keepdims=True)
    result: Matrix = centred / np.linalg.norm(centred, axis=1, keepdims=True)
    return result
