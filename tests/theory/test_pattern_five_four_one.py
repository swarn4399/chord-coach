"""The V-IV-I pattern (task 5.3, ADR-0060)."""

from __future__ import annotations

from tests.theory.pattern_songs import C_MAJOR, found


def test_five_four_one() -> None:
    assert found(C_MAJOR, "G F C") == [("V-IV-I", "V IV I", 1)]


def test_a_blues_one_seven_leading_on_to_four_is_still_home() -> None:
    assert found(C_MAJOR, "G:7 F:7 C:7 F:7") == [("V-IV-I", "V IV I", 1)]
