"""Reads the Rock Corpus's harmonic analyses as timed chords (ADR-0064).

An analysis (.har) is a set of rules, "Vr: $BP*2 I | IV V |", that expand from the rule S
into bars of Roman numerals, with the key's tonic in brackets: "[C]". The beats of a bar are
split evenly between its numerals; "." repeats the last one and an empty bar holds it. The
numerals count from the major scale in minor keys too, and the corpus doesn't mark a key as
major or minor. Its notation: rockcorpus.midside.com/harmonic_analyses.html.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np

from engine.core.types import ChordEvent

AUTHORS: Final = ("dt", "tdc")

# Two songs' analyses are named differently from their barline times.
_ANALYSIS_NAMES: Final = {
    "brown_eyed_girl": "brown-eyed_girl",
    "youve_got_that_lovin_feelin": "youve_lost_that_lovin_feelin",
}

_LETTER_PITCHES: Final = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_STEPS: Final = {"I": 0, "II": 2, "III": 4, "IV": 5, "V": 7, "VI": 9, "VII": 11}
_NUMERAL: Final = re.compile(r"([b#]?)(VII|VI|V|IV|III|II|I|vii|vi|v|iv|iii|ii|i)(?![iIvV])(.*)")
_TOKEN: Final = re.compile(r"\$[^\s|]+|\[[^\]]*\]|\|(?:\*\d+)?|[^\s|]+")
_TONIC: Final = re.compile(r"\[([A-G])([#b]?)\]")
_SEVENTH: Final = re.compile(r"7|65|43|42")


@dataclass(frozen=True)
class RockChord:
    event: ChordEvent
    tonic: int  # pitch class of the key's tonic
    step: str  # the numeral's degree as written, upper case: "bVII", "V" for V7/ii
    is_applied: bool


def read_analysis(har: str, bar_times: Sequence[float]) -> tuple[RockChord, ...]:
    """The chords of a .har file in time order; `bar_times` are its barlines, in seconds."""
    chords: list[RockChord] = []
    for start, end, numeral, tonic in _merged(_timed_numerals(_expand(har))):
        if numeral != "R":  # a rest
            times = _seconds(start, bar_times), _seconds(end, bar_times)
            chords.append(_chord(numeral, tonic, *times))
    return tuple(chords)


def read_bar_times(tim: str) -> list[float]:
    """The barline times of a .tim file: "<seconds> <bar number>" lines, from bar 0."""
    return [float(line.split()[0]) for line in tim.splitlines() if line.strip()]


def load_analyses(folder: Path) -> dict[str, dict[str, tuple[RockChord, ...]]]:
    """Every analysed song's chords by each author, by song name."""
    songs = {}
    for path in sorted(folder.glob("*.tim")):
        name = _ANALYSIS_NAMES.get(path.stem, path.stem)
        files = {author: folder / f"{name}_{author}.har" for author in AUTHORS}
        if not files["dt"].is_file():  # Bring the Noise has times but no chords
            continue
        bar_times = read_bar_times(path.read_text(encoding="latin-1"))
        songs[path.stem] = {
            author: read_analysis(file.read_text(encoding="latin-1"), bar_times)
            for author, file in files.items()
        }
    return songs


def _expand(har: str) -> list[str]:
    """The song's tokens in order: numerals, barlines and bracketed keys and meters."""
    rules = {}
    for line in har.splitlines():
        name, colon, body = line.partition("%")[0].partition(":")
        if colon:
            rules[name.strip()] = _TOKEN.findall(body)

    def expand(name: str) -> list[str]:
        tokens: list[str] = []
        for token in rules[name]:
            symbol, _, count = token.partition("*")
            part = expand(symbol[1:]) if symbol.startswith("$") else [symbol]
            tokens += part * int(count or 1)
        return tokens

    return expand("S")


def _timed_numerals(tokens: Sequence[str]) -> list[tuple[float, float, str, int]]:
    """(start, end, numeral, tonic) of each beat's numeral, in bars from the song's start."""
    timed: list[tuple[float, float, str, int]] = []
    bar: list[str] = []
    bars = 0
    tonic = 0
    numeral = "R"
    for token in tokens:
        if token != "|":
            bar.append(token)
            continue
        beats = sum(not item.startswith("[") for item in bar)
        if beats == 0:  # an empty bar holds the last numeral
            bar.append(".")
            beats = 1
        beat = 0
        for item in bar:
            if item.startswith("["):
                if key := _TONIC.fullmatch(item):
                    tonic = _pitch(key[1], key[2])
                continue
            numeral = numeral if item == "." else item
            timed.append((bars + beat / beats, bars + (beat + 1) / beats, numeral, tonic))
            beat += 1
        bar = []
        bars += 1
    return timed


def _merged(timed: Sequence[tuple[float, float, str, int]]) -> list[tuple[float, float, str, int]]:
    """The same numeral held in the same key as one."""
    merged: list[tuple[float, float, str, int]] = []
    for start, end, numeral, tonic in timed:
        if merged and merged[-1][2:] == (numeral, tonic):
            start = merged.pop()[0]
        merged.append((start, end, numeral, tonic))
    return merged


def _seconds(bar: float, bar_times: Sequence[float]) -> float:
    """When a bar position falls; past the last barline, at the last bar's pace."""
    last = len(bar_times) - 1
    if bar > last:
        return bar_times[-1] + (bar - last) * (bar_times[-1] - bar_times[-2])
    return float(np.interp(bar, range(len(bar_times)), bar_times))


def _chord(symbol: str, tonic: int, start: float, end: float) -> RockChord:
    """A chord such as "bVII", "V7/ii" or "viio65/V"."""
    numeral, _, target = symbol.partition("/")
    root, step, is_upper, suffix = _parse(numeral)
    if target:
        root += _parse(target)[0]
    event = ChordEvent(
        start_time=start,
        end_time=end,
        root_pitch_class=(tonic + root) % 12,
        quality=_quality(step, is_upper, suffix),
    )
    return RockChord(event, tonic, step, bool(target))


def _parse(numeral: str) -> tuple[int, str, bool, str]:
    """A numeral's semitones above the tonic, degree as written, case and suffix."""
    match = _NUMERAL.fullmatch(numeral)
    if match is None:
        raise ValueError(f"not a Roman numeral: {numeral!r}")
    accidental, degree, suffix = match.groups()
    semitones = _STEPS[degree.upper()] + {"": 0, "#": 1, "b": -1}[accidental]
    return semitones, accidental + degree.upper(), degree.isupper(), suffix


def _quality(step: str, is_upper: bool, suffix: str) -> str:
    """The chord quality; V7 is a dominant 7th, any other upper-case 7 a major 7th."""
    if "s4" in suffix:
        return "sus4"
    if suffix.startswith(("o", "x", "h")):
        return {"o": "dim", "x": "dim7", "h": "hdim7"}[suffix[0]]
    if suffix.startswith("a"):
        return "aug"
    has_seventh = _SEVENTH.search(suffix) is not None
    if not is_upper:
        return "min7" if has_seventh else "min"
    if "d" in suffix or (step == "V" and has_seventh):
        return "7"
    return "maj7" if has_seventh else "maj"


def _pitch(letter: str, accidental: str) -> int:
    return (_LETTER_PITCHES[letter] + {"": 0, "#": 1, "b": -1}[accidental]) % 12
