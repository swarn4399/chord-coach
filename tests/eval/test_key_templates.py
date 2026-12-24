"""5.1's template detector, kept as the key eval's comparison row (ADR-0058)."""

from __future__ import annotations

from engine.core.types import Key
from engine.theory.key import NoteSpan
from eval.key_templates import template_keys


def test_a_cadence_in_c_is_one_stretch_of_c_major() -> None:
    triads = {0: frozenset({0, 4, 7}), 5: frozenset({5, 9, 0}), 7: frozenset({7, 11, 2})}
    chords = [
        NoteSpan(2.0 * i, 2.0 * i + 2, root, triads[root])
        for i, root in enumerate((0, 5, 7, 0) * 3)
    ]

    [stretch] = template_keys(chords)

    assert stretch.key == Key(tonic_pitch_class=0, mode="major")
    assert (stretch.start_time, stretch.end_time) == (0.0, 24.0)


def test_no_sounding_chords_give_no_keys() -> None:
    assert template_keys([NoteSpan(0.0, 1.0, 0, frozenset())]) == ()
