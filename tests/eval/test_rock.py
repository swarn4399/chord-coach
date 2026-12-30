"""`make eval-rock`'s comparisons with the Rock Corpus's authors (ADR-0064, ADR-0065)."""

from __future__ import annotations

import pytest

from eval.rock import NamedStep, named_steps, tonic_agreement
from eval.rock_corpus import read_analysis

BARS = [2.0 * bar for bar in range(41)]


def test_tonic_agreement_is_the_share_of_shared_time() -> None:
    ours = [(0.0, 6.0, 0), (6.0, 10.0, 7)]
    theirs = [(0.0, 8.0, 0), (8.0, 12.0, 7)]

    assert tonic_agreement(ours, theirs) == pytest.approx(0.8)
    assert tonic_agreement([], theirs) == 0


def test_a_major_keys_chords_are_compared_by_degree() -> None:
    steps = named_steps(read_analysis("S: [Db] I | bVII | IV | I |", BARS))

    assert steps == [
        NamedStep("I", "I", is_chromatic=False),
        NamedStep("bVII", "bVII", is_chromatic=True),
        NamedStep("IV", "IV", is_chromatic=False),
        NamedStep("I", "I", is_chromatic=False),
    ]


def test_a_minor_keys_degrees_are_counted_as_the_corpus_does() -> None:
    song = "A: i | bVI | bVII | i | iv | V | vi | i |\nS: [A] $A*4"

    steps = named_steps(read_analysis(song, BARS))[:8]

    assert all(step.theirs == step.ours for step in steps)
    assert [step.theirs for step in steps if step.is_chromatic] == ["VI"]


def test_applied_and_diminished_chords_are_left_out() -> None:
    steps = named_steps(read_analysis("S: [C] I | V7/V | V | #io | ii | I |", BARS))

    assert [step.theirs for step in steps] == ["I", "V", "II", "I"]
