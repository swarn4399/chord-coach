from __future__ import annotations

import pytest

from engine.analysis.vocab import (
    QUALITIES,
    chord_symbol,
    parse_chord_label,
    simplify,
    to_harte_label,
)
from engine.core.types import ChordEvent


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("C", (0, "maj")),  # BTC abbreviates the major triad to a bare root
        ("C:maj7", (0, "maj7")),
        ("A:min", (9, "min")),
        ("F#:dom7", (6, "dom7")),
        ("B", (11, "maj")),
        ("Bb:min7", (10, "min7")),  # Chordino spells Eb/Ab/Bb as flats
        ("Eb", (3, "maj")),
        ("Ab:maj7/3", (8, "maj7")),  # slash bass dropped
        ("C/5", (0, "maj")),
    ],
)
def test_parse_chord_label(label: str, expected: tuple[int, str]) -> None:
    assert parse_chord_label(label) == expected


@pytest.mark.parametrize("label", ["N", "X"])
def test_parse_chord_label_no_chord(label: str) -> None:
    assert parse_chord_label(label) is None


@pytest.mark.parametrize(
    ("root", "quality", "expected"),
    [(0, "maj", "C:maj"), (1, "maj7", "C#:maj7"), (9, "min", "A:min"), (7, "7", "G:7")],
)
def test_to_harte_label(root: int, quality: str, expected: str) -> None:
    assert to_harte_label(_event(0.0, 1.0, root, quality)) == expected


@pytest.mark.parametrize(
    ("root", "quality", "expected"),
    [
        (0, "maj", "C"),
        (9, "min7", "Am7"),
        (6, "maj", "F#"),
        (11, "hdim7", "Bm7b5"),
        (7, "7", "G7"),
        (5, "maj7", "Fmaj7"),
    ],
)
def test_chord_symbol(root: int, quality: str, expected: str) -> None:
    assert chord_symbol(_event(0.0, 1.0, root, quality)) == expected


@pytest.mark.parametrize("quality", sorted(QUALITIES))
def test_every_quality_has_a_chord_symbol(quality: str) -> None:
    assert chord_symbol(_event(0.0, 1.0, 0, quality)).startswith("C")


# Task 1.4's gate: the Simple view keeps triads and 7ths (ADR-0005, ADR-0026).
@pytest.mark.parametrize(
    ("root", "quality", "bass", "expected_quality"),
    [
        (0, "maj9", None, "maj7"),  # Cmaj9 -> Cmaj7
        (7, "7", 11, "7"),  # G7/B -> G7 (slash bass cleared, asserted below)
        (9, "min7", None, "min7"),
        (2, "9", None, "7"),
        (4, "min11", None, "min7"),
        (5, "maj13", None, "maj7"),
        (0, "maj6", None, "maj"),
        (9, "min6", None, "min"),
        (11, "hdim7", None, "hdim7"),
        (7, "sus4", None, "sus4"),
        (0, "maj", 4, "maj"),  # C/E -> C
    ],
)
def test_simplify_reduces_quality_and_clears_bass(
    root: int, quality: str, bass: int | None, expected_quality: str
) -> None:
    event = _event(0.0, 1.0, root, quality, bass_pitch_class=bass)

    (simple,) = simplify([event])

    assert simple.root_pitch_class == root
    assert simple.quality == expected_quality
    assert simple.bass_pitch_class is None


def test_every_btc_large_vocab_quality_has_a_simple_reduction() -> None:
    btc_qualities = {
        "min", "maj", "dim", "aug", "min6", "maj6", "min7",
        "minmaj7", "maj7", "7", "dim7", "hdim7", "sus2", "sus4",
    }  # fmt: skip
    assert btc_qualities <= QUALITIES


def test_simplify_drops_passing_chord_and_stretches_the_chord_before() -> None:
    # C | G/B passing on the "and" of beat 4 | Am  ->  C (stretched) | Am
    events = [
        _event(0.0, 3.5, 0, "maj"),
        _event(3.5, 4.0, 7, "maj", bass_pitch_class=11, is_passing=True),
        _event(4.0, 8.0, 9, "min"),
    ]

    simple = simplify(events)

    assert [(e.start_time, e.end_time, e.root_pitch_class) for e in simple] == [
        (0.0, 4.0, 0),
        (4.0, 8.0, 9),
    ]


def test_simplify_drops_passing_chord_after_a_gap_without_stretching() -> None:
    events = [
        _event(0.0, 1.0, 0, "maj"),
        _event(1.5, 2.0, 7, "maj", is_passing=True),  # after an "N" gap
    ]

    simple = simplify(events)

    assert [(e.start_time, e.end_time) for e in simple] == [(0.0, 1.0)]


def test_simplify_merges_neighbours_that_reduce_to_the_same_chord() -> None:
    events = [
        _event(0.0, 1.0, 0, "maj9", confidence=0.6),
        _event(1.0, 4.0, 0, "maj7", confidence=1.0),
        _event(4.0, 5.0, 0, "maj", confidence=0.5),
    ]

    simple = simplify(events)

    assert len(simple) == 2
    merged = simple[0]
    assert (merged.start_time, merged.end_time, merged.quality) == (0.0, 4.0, "maj7")
    assert merged.confidence == pytest.approx((0.6 * 1.0 + 1.0 * 3.0) / 4.0)
    assert simple[1].quality == "maj"


def test_simplify_merges_across_a_dropped_passing_chord() -> None:
    # C | passing F | C  ->  one C
    events = [
        _event(0.0, 1.5, 0, "maj"),
        _event(1.5, 2.0, 5, "maj", is_passing=True),
        _event(2.0, 3.0, 0, "maj"),
    ]

    simple = simplify(events)

    assert [(e.start_time, e.end_time, e.root_pitch_class) for e in simple] == [(0.0, 3.0, 0)]


def test_simplify_does_not_merge_identical_chords_across_a_gap() -> None:
    events = [_event(0.0, 1.0, 0, "maj"), _event(2.0, 3.0, 0, "maj")]

    assert len(simplify(events)) == 2


def _event(
    start: float,
    end: float,
    root: int,
    quality: str,
    *,
    bass_pitch_class: int | None = None,
    is_passing: bool = False,
    confidence: float = 1.0,
) -> ChordEvent:
    return ChordEvent(
        start_time=start,
        end_time=end,
        root_pitch_class=root,
        quality=quality,
        bass_pitch_class=bass_pitch_class,
        is_passing=is_passing,
        confidence=confidence,
    )
