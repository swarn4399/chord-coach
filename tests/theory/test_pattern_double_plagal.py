"""The double plagal pattern (task 5.3, ADR-0060)."""

from __future__ import annotations

from tests.theory.pattern_songs import C_MAJOR, found


def test_double_plagal() -> None:
    assert found(C_MAJOR, "Bb F C") == [("double plagal", "♭VII IV I", 1)]


def test_a_minor_seventh_degree_is_not_a_match() -> None:
    assert found(C_MAJOR, "Bb:min F C") == []
