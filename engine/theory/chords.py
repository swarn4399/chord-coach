"""What notes each chord quality has, as semitones above the root (ADR-0057).

The qualities are `analysis.vocab.QUALITIES`, which `theory` may not import (CLAUDE.md's
layer rules); tests/theory/test_chords.py fails if the two lists ever differ. The notes
follow the Harte chord shorthands the vocab uses (`11` is 1 3 5 b7 9 11, and so on).

`chord_type` sorts any chord into the six types the key model counts (ADR-0058).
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


# The chord types the key model tells apart (ADR-0058), in table column order.
CHORD_TYPES: Final = ("major", "minor", "dominant7", "diminished", "augmented", "other")


def chord_type(root: int, notes: frozenset[int]) -> int:
    """The index in `CHORD_TYPES` of a chord, from its root and its notes.

    A dominant 7th is a major 3rd with a flat 7th, whatever else it has (`13`, `7(#9)`).
    """
    intervals = {(note - root) % 12 for note in notes}
    if {4, 10} <= intervals:
        return CHORD_TYPES.index("dominant7")
    for name, third, fifth in (("major", 4, 7), ("minor", 3, 7), ("diminished", 3, 6)):
        if {third, fifth} <= intervals:
            return CHORD_TYPES.index(name)
    if {4, 8} <= intervals:
        return CHORD_TYPES.index("augmented")
    return CHORD_TYPES.index("other")
