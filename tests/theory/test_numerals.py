"""Roman numerals and key-aware spelling: the pattern tests (task 5.2's gate, ADR-0059)."""

from __future__ import annotations

import pytest

from engine.analysis.vocab import QUALITIES
from engine.core.types import ChordEvent, ChordLabel, Key, KeyStretch
from engine.theory.numerals import QUALITY_NUMERALS, key_stretch, label_chords, root_names

NAMES = {
    "C": 0,
    "C#": 1,
    "Db": 1,
    "D": 2,
    "Eb": 3,
    "E": 4,
    "F": 5,
    "F#": 6,
    "Gb": 6,
    "G": 7,
    "Ab": 8,
}
NAMES |= {"G#": 8, "A": 9, "Bb": 10, "B": 11}

C_MAJOR = Key(tonic_pitch_class=0, mode="major")
A_MINOR = Key(tonic_pitch_class=9, mode="minor")
C_MINOR = Key(tonic_pitch_class=0, mode="minor")
F_MINOR = Key(tonic_pitch_class=5, mode="minor")


def _chords(*symbols: str) -> list[ChordEvent]:
    """Back-to-back 2 s chords from "root:quality" strings, such as "A:min7"."""
    events = []
    for index, symbol in enumerate(symbols):
        root, quality = symbol.split(":")
        events.append(
            ChordEvent(
                start_time=2.0 * index,
                end_time=2.0 * index + 2,
                root_pitch_class=NAMES[root],
                quality=quality,
            )
        )
    return events


def _labels(key: Key, *symbols: str) -> tuple[ChordLabel, ...]:
    events = _chords(*symbols)
    return label_chords(events, [key_stretch(0.0, events[-1].end_time, key)])


def _numerals(key: Key, *symbols: str) -> list[str]:
    return [label.numeral for label in _labels(key, *symbols)]


def _names(key: Key, *symbols: str) -> list[str]:
    return [label.root_name for label in _labels(key, *symbols)]


def test_every_vocab_quality_has_a_numeral_form() -> None:
    assert set(QUALITY_NUMERALS) == QUALITIES


def test_the_diatonic_triads_of_a_major_key() -> None:
    chords = ("C:maj", "D:min", "E:min", "F:maj", "G:maj", "A:min", "B:dim")

    assert _numerals(C_MAJOR, *chords) == ["I", "ii", "iii", "IV", "V", "vi", "vii°"]


def test_sevenths_keep_their_seventh_and_extensions_drop() -> None:
    chords = ("C:maj7", "D:min7", "G:7", "B:hdim7", "G:13", "C:maj9", "C:maj6", "D:min9")

    assert _numerals(C_MAJOR, *chords) == [
        "Imaj7",
        "ii7",
        "V7",
        "viiø7",
        "V7",
        "Imaj7",
        "I",
        "ii7",
    ]


def test_suspended_and_augmented_chords() -> None:
    assert _numerals(C_MAJOR, "G:sus4", "G:aug", "C:sus2") == ["Vsus4", "V+", "Isus2"]


def test_minor_keys_count_from_natural_minor_with_a_plain_v_and_vii() -> None:
    chords = ("A:min", "B:dim", "C:maj", "D:min", "E:7", "F:maj", "G:maj", "G#:dim7")

    assert _numerals(A_MINOR, *chords) == ["i", "ii°", "III", "iv", "V7", "VI", "VII", "vii°7"]


def test_borrowed_chords_are_flat_degrees() -> None:
    assert _numerals(C_MAJOR, "Bb:maj", "Ab:maj", "Eb:maj", "Db:maj", "F:min") == [
        "♭VII",
        "♭VI",
        "♭III",
        "♭II",
        "iv",
    ]


def test_a_chromatic_dominant_a_fifth_above_the_next_root_is_applied() -> None:
    assert _numerals(C_MAJOR, "D:7", "G:maj") == ["V7/V", "V"]
    assert _numerals(C_MAJOR, "A:7", "D:min") == ["V7/ii", "ii"]
    assert _numerals(C_MAJOR, "D:maj", "G:7") == ["V/V", "V7"]


def test_a_tonic_with_a_flat_seventh_is_the_dominant_of_iv() -> None:
    assert _numerals(C_MAJOR, "C:7", "F:maj") == ["V7/IV", "IV"]
    assert _numerals(C_MAJOR, "C:maj", "F:maj") == ["I", "IV"]  # no Bb: just I


def test_a_chain_of_applied_dominants_reads_each_one() -> None:
    chords = ("E:7", "A:7", "D:7", "G:7", "C:maj")

    assert _numerals(C_MAJOR, *chords) == ["V7/vi", "V7/ii", "V7/V", "V7", "I"]


def test_a_chromatic_diminished_chord_a_semitone_below_its_resolution() -> None:
    assert _numerals(C_MAJOR, "C#:dim7", "D:min") == ["vii°7/ii", "ii"]
    assert _numerals(C_MAJOR, "F#:hdim7", "G:maj") == ["viiø7/V", "V"]


def test_without_its_resolution_a_chromatic_chord_keeps_its_plain_name() -> None:
    assert _numerals(C_MAJOR, "D:maj", "C:maj") == ["II", "I"]
    assert _numerals(C_MAJOR, "E:maj", "F:maj") == ["III", "IV"]
    assert _numerals(C_MAJOR, "C#:dim7", "C:maj") == ["♯i°7", "I"]
    assert _numerals(C_MAJOR, "D:7") == ["II7"]  # the last chord: nothing confirms it


def test_applied_chords_in_a_minor_key() -> None:
    assert _numerals(A_MINOR, "A:7", "D:min") == ["V7/iv", "iv"]  # the C# is chromatic
    assert _numerals(A_MINOR, "E:7", "A:min") == ["V7", "i"]  # G# is the leading tone


def test_a_raised_seventh_that_isnt_a_leading_tone_chord_is_marked() -> None:
    assert _numerals(C_MINOR, "B:maj") == ["♯VII"]
    assert _numerals(C_MINOR, "Bb:maj") == ["VII"]


def test_roots_are_spelled_from_the_degree_they_are_named_from() -> None:
    assert _names(F_MINOR, "Db:maj", "Eb:maj", "Bb:min", "C:7") == ["Db", "Eb", "Bb", "C"]
    assert _names(C_MAJOR, "Ab:maj", "Db:maj", "C#:dim7") == ["Ab", "Db", "C#"]
    assert _names(C_MINOR, "E:maj", "A:maj") == ["E", "A"]  # #III and #VI, not Fb or Bbb


# ADR-0065: a chromatic step has one numeral, whatever the key's own accidentals.
@pytest.mark.parametrize("tonic", range(12))
def test_a_chromatic_step_has_the_same_numeral_in_every_key(tonic: int) -> None:
    major = Key(tonic_pitch_class=tonic, mode="major")
    minor = Key(tonic_pitch_class=tonic, mode="minor")

    def step(key: Key, semitones: int, quality: str) -> str:
        root = (tonic + semitones) % 12
        event = ChordEvent(start_time=0, end_time=2, root_pitch_class=root, quality=quality)
        [label] = label_chords([event], [key_stretch(0.0, 2.0, key)])
        return label.numeral

    assert [step(major, n, "maj") for n in (1, 3, 6, 8, 10)] == ["♭II", "♭III", "♭V", "♭VI", "♭VII"]
    assert [step(minor, n, "maj") for n in (1, 4, 6, 9, 11)] == ["♭II", "♯III", "♭V", "♯VI", "♯VII"]
    assert step(major, 1, "dim7") == "♯i°7"
    assert step(minor, 9, "hdim7") == "♯viø7"


def test_a_minor_keys_raised_sixth_and_third_are_spelled_raised() -> None:
    assert _numerals(A_MINOR, "F#:min") == ["♯vi"]
    assert _names(A_MINOR, "F#:min", "C#:maj") == ["F#", "C#"]  # not Gb and Db
    assert _names(Key(tonic_pitch_class=8, mode="minor"), "F:maj") == ["F"]  # not E#


def test_a_chromatic_root_takes_the_spelling_with_fewer_accidentals() -> None:
    b_flat_major = Key(tonic_pitch_class=10, mode="major")
    b_major = Key(tonic_pitch_class=11, mode="major")

    assert _names(b_flat_major, "B:maj") == ["B"]  # not Cb
    assert _numerals(b_flat_major, "B:maj") == ["♭II"]
    assert _names(b_major, "F:maj") == ["F"]  # not E#
    assert _numerals(C_MAJOR, "Gb:maj") == ["♭V"]  # a tie: the flat


def test_a_flat_chord_and_a_leading_tone_chord_on_one_pitch_differ() -> None:
    events = _chords("Db:maj", "C#:dim7", "D:min")
    keys = [key_stretch(0.0, 6.0, C_MAJOR)]

    labels = label_chords(events, keys)

    assert [(label.root_name, label.numeral) for label in labels[:2]] == [
        ("Db", "♭II"),
        ("C#", "vii°7/ii"),
    ]


@pytest.mark.parametrize(
    ("key", "names"),
    [
        (C_MAJOR, ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")),
        (F_MINOR, ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")),
        (A_MINOR, ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B")),
        (
            Key(tonic_pitch_class=9, mode="major"),
            ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B"),
        ),
        (
            Key(tonic_pitch_class=6, mode="major"),
            ("C", "C#", "D", "D#", "E", "E#", "F#", "G", "G#", "A", "A#", "B"),
        ),
    ],
)
def test_a_keys_usual_spellings(key: Key, names: tuple[str, ...]) -> None:
    assert root_names(key) == names


def test_each_chord_is_read_in_the_key_stretch_it_starts_in() -> None:
    events = _chords("C:maj", "G:maj", "D:maj", "A:maj")
    keys = [
        key_stretch(0.0, 4.0, C_MAJOR),
        key_stretch(4.0, 8.0, Key(tonic_pitch_class=2, mode="major")),
    ]

    assert [label.numeral for label in label_chords(events, keys)] == ["I", "V", "I", "V"]


def test_without_keys_there_are_no_labels() -> None:
    assert label_chords(_chords("C:maj"), []) == ()


def test_a_key_stretch_carries_its_spellings() -> None:
    stretch = key_stretch(0.0, 1.0, F_MINOR)

    assert stretch == KeyStretch(
        start_time=0.0, end_time=1.0, key=F_MINOR, root_names=root_names(F_MINOR)
    )
