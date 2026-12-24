"""What notes each chord quality has, as semitones above the root (ADR-0057).

The qualities are `analysis.vocab.QUALITIES`, which `theory` may not import (CLAUDE.md's
layer rules); tests/theory/test_chords.py fails if the two lists ever differ. The notes
follow the Harte chord shorthands the vocab uses (`11` is 1 3 5 b7 9 11, and so on).
"""

from __future__ import annotations

from typing import Final

from engine.core.types import ChordEvent

QUALITY_INTERVALS: Final[dict[str, tuple[int, ...]]] = {
    "maj": (0, 4, 7),
    "min": (0, 3, 7),
    "dim": (0, 3, 6),
    "aug": (0, 4, 8),
    "sus2": (0, 2, 7),
    "sus4": (0, 5, 7),
    "maj6": (0, 4, 7, 9),
    "min6": (0, 3, 7, 9),
    "7": (0, 4, 7, 10),
    "maj7": (0, 4, 7, 11),
    "min7": (0, 3, 7, 10),
    "minmaj7": (0, 3, 7, 11),
    "dim7": (0, 3, 6, 9),
    "hdim7": (0, 3, 6, 10),
    "9": (0, 4, 7, 10, 2),
    "maj9": (0, 4, 7, 11, 2),
    "min9": (0, 3, 7, 10, 2),
    "11": (0, 4, 7, 10, 2, 5),
    "min11": (0, 3, 7, 10, 2, 5),
    "13": (0, 4, 7, 10, 2, 5, 9),
    "maj13": (0, 4, 7, 11, 2, 5, 9),
    "min13": (0, 3, 7, 10, 2, 5, 9),
}


def chord_notes(event: ChordEvent) -> frozenset[int]:
    """The chord's pitch classes: `Am7` is A C E G, {9, 0, 4, 7}."""
    return frozenset(
        (event.root_pitch_class + interval) % 12 for interval in QUALITY_INTERVALS[event.quality]
    )
