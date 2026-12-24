"""The quality -> notes table (ADR-0057)."""

from __future__ import annotations

import pytest

from engine.analysis.vocab import QUALITIES
from engine.core.types import ChordEvent
from engine.theory.chords import QUALITY_INTERVALS, chord_notes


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
