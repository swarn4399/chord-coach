"""The minor plagal pattern (task 5.3, ADR-0060)."""

from __future__ import annotations

from tests.theory.pattern_songs import C_MAJOR, found


def test_minor_plagal() -> None:
    assert found(C_MAJOR, "F F:min C") == [("minor plagal", "IV iv I", 1)]


def test_a_minor_four_alone_is_not_a_match() -> None:
    assert found(C_MAJOR, "F:min C") == []
