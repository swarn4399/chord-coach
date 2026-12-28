"""The doo-wop pattern (task 5.3, ADR-0060)."""

from __future__ import annotations

from tests.theory.pattern_songs import C_MAJOR, found


def test_with_a_four() -> None:
    assert found(C_MAJOR, "C A:min F G") == [("doo-wop", "I vi IV V", 1)]


def test_with_a_two() -> None:
    assert found(C_MAJOR, "C A:min D:min G") == [("doo-wop", "I vi ii V", 1)]
