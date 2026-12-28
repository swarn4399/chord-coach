"""The four-chord loop pattern (task 5.3, ADR-0060)."""

from __future__ import annotations

import pytest

from tests.theory.pattern_songs import A_MINOR, C_MAJOR, found


@pytest.mark.parametrize(
    ("song", "numerals"),
    [
        ("C G A:min F", "I V vi IV"),
        ("G A:min F C", "V vi IV I"),
        ("A:min F C G", "vi IV I V"),
        ("F C G A:min", "IV I V vi"),
    ],
)
def test_major_key_from_any_starting_chord(song: str, numerals: str) -> None:
    assert found(C_MAJOR, song) == [("four-chord loop", numerals, 1)]


@pytest.mark.parametrize(
    ("song", "numerals"),
    [
        ("A:min F C G", "i VI III VII"),
        ("F C G A:min", "VI III VII i"),
        ("C G A:min F", "III VII i VI"),
        ("G A:min F C", "VII i VI III"),
    ],
)
def test_minor_key_from_any_starting_chord(song: str, numerals: str) -> None:
    assert found(A_MINOR, song) == [("four-chord loop", numerals, 1)]
