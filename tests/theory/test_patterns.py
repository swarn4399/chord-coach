"""The rules every pattern shares: repeats, overlaps, sus chords, breaks (task 5.3, ADR-0060)."""

from __future__ import annotations

from engine.core.types import Key
from engine.theory.numerals import key_stretch
from engine.theory.patterns import PatternMatch, find_patterns
from tests.theory.pattern_songs import A_MINOR, C_MAJOR, chords, found, matches

TWO_FIVE_ONE = ("ii-V-I", "ii V I", 1)


def test_a_match_says_when_and_in_which_key() -> None:
    assert matches(C_MAJOR, "E:min D:min G C F") == (
        PatternMatch("ii-V-I", 2.0, 8.0, C_MAJOR, ("ii", "V", "I"), 1),
    )


def test_no_keys_no_patterns() -> None:
    assert find_patterns([], []) == ()


def test_back_to_back_passes_are_one_match_of_whole_passes() -> None:
    [match] = matches(C_MAJOR, "C G A:min F C G A:min F C G")

    assert (match.numerals, match.repeats) == (("I", "V", "vi", "IV"), 2)
    assert (match.start_time, match.end_time) == (0.0, 16.0)


def test_a_chord_between_passes_makes_two_matches() -> None:
    assert found(C_MAJOR, "D:min G C E:min D:min G C") == [TWO_FIVE_ONE, TWO_FIVE_ONE]


def test_passes_with_different_numerals_are_separate_matches() -> None:
    assert found(C_MAJOR, "C A:min F G C A:min D:min G") == [
        ("doo-wop", "I vi IV V", 1),
        ("doo-wop", "I vi ii V", 1),
    ]


def test_the_longer_pattern_wins_when_two_chords_are_shared() -> None:
    assert found(C_MAJOR, "C A:min F G C") == [("doo-wop", "I vi IV V", 1)]
    assert found(C_MAJOR, "Bb F C G A:min") == [("four-chord loop", "IV I V vi", 1)]


def test_two_patterns_may_share_one_chord() -> None:
    assert found(C_MAJOR, "D:min G C A:min F G") == [TWO_FIVE_ONE, ("doo-wop", "I vi IV V", 1)]


def test_touching_chords_with_the_same_triad_count_as_one() -> None:
    assert found(C_MAJOR, "D:min G G:7 C") == [TWO_FIVE_ONE]


def test_a_sus_chord_joins_a_chord_on_the_same_root() -> None:
    assert found(C_MAJOR, "D:min G:sus4 G C") == [TWO_FIVE_ONE]
    assert found(C_MAJOR, "D:min D:sus2 G C:sus4 C") == [TWO_FIVE_ONE]


def test_a_sus_chord_alone_counts_only_as_five_in_major() -> None:
    assert found(C_MAJOR, "D:min G:sus4 C") == [TWO_FIVE_ONE]
    assert found(C_MAJOR, "D:sus4 G C") == []
    assert found(A_MINOR, "B:hdim7 E:sus4 A:min") == []


def test_another_chord_breaks_a_pattern() -> None:
    assert found(C_MAJOR, "D:min G A:min C") == []


def test_a_silence_breaks_a_pattern() -> None:
    assert found(C_MAJOR, "D:min G N C") == []


def test_a_silence_splits_a_run_of_passes() -> None:
    assert found(C_MAJOR, "D:min G C N D:min G C") == [TWO_FIVE_ONE, TWO_FIVE_ONE]


def test_a_key_change_breaks_a_pattern() -> None:
    g_major = Key(tonic_pitch_class=7, mode="major")
    keys = [key_stretch(0.0, 4.0, C_MAJOR), key_stretch(4.0, 6.0, g_major)]

    assert find_patterns(chords("D:min G C"), keys) == ()
