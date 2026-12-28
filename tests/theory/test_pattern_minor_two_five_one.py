"""The ii-V-I pattern (task 5.3, ADR-0060)."""

from __future__ import annotations

from tests.theory.pattern_songs import A_MINOR, C_MAJOR, found


def test_major_key() -> None:
    assert found(C_MAJOR, "D:min G C") == [("ii-V-I", "ii V I", 1)]


def test_jazz_chords_are_the_same_pattern() -> None:
    assert found(C_MAJOR, "D:min9 G:13 C:maj7") == [("ii-V-I", "ii V I", 1)]


def test_minor_key_with_a_half_diminished_two() -> None:
    assert found(A_MINOR, "B:hdim7 E:7 A:min") == [("ii-V-I", "ii° V i", 1)]


def test_minor_key_with_a_minor_two() -> None:
    assert found(A_MINOR, "B:min E A:min") == [("ii-V-I", "ii V i", 1)]


def test_a_minor_five_is_not_a_match() -> None:
    assert found(A_MINOR, "B:hdim7 E:min A:min") == []
