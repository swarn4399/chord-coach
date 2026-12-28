"""The IV-V-I pattern (task 5.3, ADR-0060)."""

from __future__ import annotations

from tests.theory.pattern_songs import C_MAJOR, found


def test_four_five_one() -> None:
    assert found(C_MAJOR, "F G C") == [("IV-V-I", "IV V I", 1)]


def test_resolving_elsewhere_is_not_a_match() -> None:
    assert found(C_MAJOR, "F G A:min") == []
