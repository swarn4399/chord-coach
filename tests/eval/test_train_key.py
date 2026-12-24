"""Learning the chord-in-key table (ADR-0058)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from engine.core.types import Key
from engine.theory.chords import CHORD_TYPES
from engine.theory.key import NoteSpan
from eval.key_annotations import AnnotatedSong, AnnotatedStretch
from eval.train_key import count_seconds, learn_table, module_text

MAJOR, DOMINANT7 = CHORD_TYPES.index("major"), CHORD_TYPES.index("dominant7")
C_TRIAD, G7 = frozenset({0, 4, 7}), frozenset({7, 11, 2, 5})


def _song(stretches: tuple[AnnotatedStretch, ...], chords: tuple[NoteSpan, ...]) -> AnnotatedSong:
    return AnnotatedSong("Artist", "Song", Path("song.lab"), stretches, chords, 0.0, 0.0)


def test_seconds_are_counted_by_root_above_the_tonic_and_pooled_over_keys() -> None:
    in_c = _song(
        (AnnotatedStretch(0.0, 6.0, "C", Key(tonic_pitch_class=0, mode="major")),),
        (NoteSpan(0.0, 4.0, 0, C_TRIAD), NoteSpan(4.0, 6.0, 7, G7)),
    )
    in_d = _song(
        (AnnotatedStretch(0.0, 3.0, "D", Key(tonic_pitch_class=2, mode="major")),),
        (NoteSpan(0.0, 3.0, 2, frozenset({2, 6, 9})),),
    )

    counts = count_seconds([in_c, in_d])

    assert counts[0, 0, MAJOR] == 7.0  # I: 4 s of C in C, 3 s of D in D
    assert counts[0, 7, DOMINANT7] == 2.0  # V7
    assert counts[1].sum() == 0.0  # no minor time


def test_a_chord_counts_only_for_the_time_inside_a_major_or_minor_stretch() -> None:
    song = _song(
        (
            AnnotatedStretch(0.0, 2.0, "C", Key(tonic_pitch_class=0, mode="major")),
            AnnotatedStretch(2.0, 4.0, "C:mixolydian", None),
        ),
        (NoteSpan(0.0, 4.0, 0, C_TRIAD),),
    )

    assert count_seconds([song]).sum() == 2.0


def test_smoothing_leaves_no_chord_impossible_and_each_mode_sums_to_1() -> None:
    counts = np.zeros((2, 12, len(CHORD_TYPES)))
    counts[0, 0, MAJOR] = 100.0

    table = learn_table(counts, smoothing=1.0)

    assert all(math.isfinite(value) for row in table.major + table.minor for value in row)
    for mode in (table.major, table.minor):
        assert math.isclose(sum(math.exp(v) for row in mode for v in row), 1.0, abs_tol=1e-3)
    assert table.major[0][MAJOR] > table.major[7][DOMINANT7]


def test_the_written_module_holds_the_table() -> None:
    counts = np.ones((2, 12, len(CHORD_TYPES)))
    table = learn_table(counts, smoothing=0.0)
    namespace: dict[str, object] = {}

    exec(module_text(table, smoothing=0.0), namespace)

    assert namespace["MAJOR"] == table.major
    assert namespace["MINOR"] == table.minor
