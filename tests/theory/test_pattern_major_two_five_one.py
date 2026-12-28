"""The II-V-I pattern (task 5.3, ADR-0060)."""

from __future__ import annotations

from tests.theory.pattern_songs import C_MAJOR, found


def test_a_major_two_has_its_own_name() -> None:
    assert found(C_MAJOR, "D G C") == [("II-V-I", "II V I", 1)]


def test_with_sevenths() -> None:
    assert found(C_MAJOR, "D:7 G:7 C") == [("II-V-I", "II V I", 1)]
