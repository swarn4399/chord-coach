"""The quality -> notes table (ADR-0057) and the chord types (ADR-0058)."""

from __future__ import annotations

import pytest

from engine.analysis.vocab import QUALITIES
from engine.core.types import ChordEvent
from engine.theory.chords import CHORD_TYPES, QUALITY_INTERVALS, chord_notes, chord_type


def test_every_vocab_quality_has_notes_and_no_other() -> None:
    assert set(QUALITY_INTERVALS) == QUALITIES


@pytest.mark.parametrize(
    ("root", "quality", "notes"),
    [
        (0, "maj", {0, 4, 7}),
        (9, "min7", {9, 0, 4, 7}),
        (7, "7", {7, 11, 2, 5}),
        (11, "hdim7", {11, 2, 5, 9}),
        (2, "sus4", {2, 7, 9}),
    ],
)
def test_a_chord_has_the_notes_of_its_root_and_quality(
    root: int, quality: str, notes: set[int]
) -> None:
    event = ChordEvent(start_time=0, end_time=1, root_pitch_class=root, quality=quality)

    assert chord_notes(event) == notes


@pytest.mark.parametrize(
    ("root", "quality", "kind"),
    [
        (0, "maj", "major"),
        (0, "maj7", "major"),
        (9, "min7", "minor"),
        (2, "min7", "minor"),  # Dm7 holds an F major triad, but its root makes it minor
        (7, "7", "dominant7"),
        (7, "13", "dominant7"),
        (11, "hdim7", "diminished"),
        (11, "dim7", "diminished"),
        (0, "aug", "augmented"),
        (2, "sus4", "other"),
    ],
)
def test_a_chord_has_one_of_six_types_from_its_root_and_notes(
    root: int, quality: str, kind: str
) -> None:
    event = ChordEvent(start_time=0, end_time=1, root_pitch_class=root, quality=quality)

    assert CHORD_TYPES[chord_type(root, chord_notes(event))] == kind


def test_a_dominant_7th_with_a_sharp_9_is_still_a_dominant_7th() -> None:
    g7_sharp9 = frozenset({7, 11, 2, 5, 10})  # G B D F A#: the #9 sounds like a minor 3rd

    assert CHORD_TYPES[chord_type(7, g7_sharp9)] == "dominant7"
