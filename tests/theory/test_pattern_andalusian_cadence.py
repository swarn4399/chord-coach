"""The Andalusian cadence pattern (task 5.3, ADR-0060)."""

from __future__ import annotations

from tests.theory.pattern_songs import A_MINOR, found


def test_andalusian_cadence() -> None:
    assert found(A_MINOR, "A:min G F E") == [("Andalusian cadence", "i VII VI V", 1)]


def test_a_minor_five_is_not_a_match() -> None:
    assert found(A_MINOR, "A:min G F E:min") == []
