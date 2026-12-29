"""The fixed explanations: complete, and right in every key (task 5.4, ADR-0061)."""

from __future__ import annotations

import re

import pytest

from engine.core.types import Key, PatternName
from engine.theory.explanations import Explanation, explain, explained_patterns
from engine.theory.numerals import key_stretch
from engine.theory.patterns import _PATTERNS, PatternMatch
from tests.theory.pattern_songs import C_MAJOR, chords

LETTERS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
FORMS = [(name, mode) for mode in _PATTERNS for name in dict.fromkeys(_PATTERNS[mode].values())]


def _explain(name: PatternName, tonic: int, mode: str) -> Explanation:
    key = Key.model_validate({"tonic_pitch_class": tonic, "mode": mode})
    return explain(PatternMatch(name, 0.0, 8.0, key, (), 1))


def _pitch(name: str) -> int:
    return (LETTERS[name[0]] + name.count("#") - name.count("b")) % 12


@pytest.mark.parametrize(("name", "mode"), FORMS)
def test_every_pattern_is_explained_in_every_key(name: PatternName, mode: str) -> None:
    for tonic in range(12):
        explanation = _explain(name, tonic, mode)
        assert explanation.why_it_works.endswith(".")
        assert explanation.listen_for.endswith(".")


@pytest.mark.parametrize(("name", "mode"), FORMS)
def test_a_note_said_to_be_in_a_chord_is_in_its_triad(name: PatternName, mode: str) -> None:
    for tonic in range(12):
        explanation = _explain(name, tonic, mode)
        text = f"{explanation.why_it_works} {explanation.listen_for}"
        for note, root, minor in re.findall(r"([A-G][#b]*) in the ([A-G][#b]*)(m?) chord", text):
            above = (_pitch(note) - _pitch(root)) % 12
            assert above in ((0, 3, 7) if minor else (0, 4, 7)), text


@pytest.mark.parametrize(("name", "mode"), FORMS)
def test_a_half_step_below_is_a_half_step(name: PatternName, mode: str) -> None:
    for tonic in range(12):
        text = _explain(name, tonic, mode).why_it_works
        for note, target in re.findall(
            r"([A-G][#b]*)(?: in the \S+ chord)? sits (?:just )?a half step below ([A-G][#b]*)",
            text,
        ):
            assert (_pitch(target) - _pitch(note)) % 12 == 1, text


def test_the_names_are_those_of_the_key() -> None:
    assert _explain("ii-V-I", 0, "major").listen_for == "the B in the G chord rising to C."
    assert _explain("ii-V-I", 10, "major").listen_for == "the A in the F chord rising to Bb."
    assert _explain("ii-V-I", 9, "minor").listen_for == (
        "the G# in the E chord rising to A, and the darker Am it lands on."
    )


def test_an_altered_third_keeps_its_letter() -> None:
    assert _explain("II-V-I", 0, "major").listen_for.startswith("the F# in the D chord")
    assert _explain("II-V-I", 5, "major").listen_for.startswith("the B in the G chord")
    assert _explain("minor plagal", 0, "major").listen_for.endswith("A, Ab, G.")
    assert _explain("minor plagal", 9, "major").listen_for.endswith("F#, F, E.")
    assert _explain("minor plagal", 3, "major").listen_for.endswith("C, Cb, Bb.")


def test_explained_patterns_are_the_matches_with_their_texts() -> None:
    events = chords("C D:min G C D:min G C")

    [pattern] = explained_patterns(events, [key_stretch(0.0, 14.0, C_MAJOR)])

    assert (pattern.name, pattern.start_time, pattern.end_time) == ("ii-V-I", 2.0, 14.0)
    assert (pattern.numerals, pattern.repeats) == (("ii", "V", "I"), 2)
    assert pattern.listen_for == "the B in the G chord rising to C."
    assert pattern.why_it_works.startswith("Each chord's root falls a fifth")
