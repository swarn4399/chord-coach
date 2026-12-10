from __future__ import annotations

import pytest

from engine.analysis.vocab import parse_chord_label


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("C", (0, "maj")),  # BTC abbreviates the major triad to a bare root
        ("C:maj7", (0, "maj7")),
        ("A:min", (9, "min")),
        ("F#:dom7", (6, "dom7")),
        ("B", (11, "maj")),
    ],
)
def test_parse_chord_label(label: str, expected: tuple[int, str]) -> None:
    assert parse_chord_label(label) == expected


@pytest.mark.parametrize("label", ["N", "X"])
def test_parse_chord_label_no_chord(label: str) -> None:
    assert parse_chord_label(label) is None
