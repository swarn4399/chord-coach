"""Named chord progressions, such as ii-V-I, found in a song's Simple view (ADR-0060).

Each chord is read as its scale degree and basic triad in its key stretch, not as the
numeral the page shows: V7/IV on a C7 in C would hide the I that ends a V-IV-I.
Sevenths don't matter, and touching chords with the same root and triad count as one.
A sus chord joins a touching chord on its root; alone, it only counts as V in major. An
unnamed chord, a silence or a key change breaks a pattern.

When two matches share two or more chords the longer is kept, and back-to-back passes of
one pattern make one match with a count.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from typing import Final, Literal

from engine.core.types import ChordEvent, Key, KeyStretch
from engine.theory.chords import QUALITY_INTERVALS

PatternName = Literal[
    "ii-V-I",
    "II-V-I",
    "IV-V-I",
    "V-IV-I",
    "four-chord loop",
    "doo-wop",
    "Andalusian cadence",
    "double plagal",
    "minor plagal",
]
_Triad = Literal["major", "minor", "diminished", "sus"]

# The chords the patterns use, by semitones above the tonic and triad.
_NUMERALS: Final[dict[str, dict[tuple[int, _Triad], str]]] = {
    "major": {
        (0, "major"): "I",
        (2, "minor"): "ii",
        (2, "major"): "II",
        (5, "major"): "IV",
        (5, "minor"): "iv",
        (7, "major"): "V",
        (7, "sus"): "V",
        (9, "minor"): "vi",
        (10, "major"): "♭VII",
    },
    "minor": {
        (0, "minor"): "i",
        (2, "minor"): "ii",
        (2, "diminished"): "ii°",
        (3, "major"): "III",
        (7, "major"): "V",
        (8, "major"): "VI",
        (10, "major"): "VII",
    },
}

# The four-chord loop counts from whichever of its chords it starts on.
_PATTERNS: Final[dict[str, dict[str, PatternName]]] = {
    "major": {
        "ii V I": "ii-V-I",
        "II V I": "II-V-I",
        "IV V I": "IV-V-I",
        "V IV I": "V-IV-I",
        "I V vi IV": "four-chord loop",
        "V vi IV I": "four-chord loop",
        "vi IV I V": "four-chord loop",
        "IV I V vi": "four-chord loop",
        "I vi IV V": "doo-wop",
        "I vi ii V": "doo-wop",
        "♭VII IV I": "double plagal",
        "IV iv I": "minor plagal",
    },
    "minor": {
        "ii V i": "ii-V-I",
        "ii° V i": "ii-V-I",
        "i VI III VII": "four-chord loop",
        "VI III VII i": "four-chord loop",
        "III VII i VI": "four-chord loop",
        "VII i VI III": "four-chord loop",
        "i VII VI V": "Andalusian cadence",
    },
}


@dataclass(frozen=True)
class PatternMatch:
    """One pattern, played `repeats` times in a row; `numerals` are one pass, as played."""

    name: PatternName
    start_time: float
    end_time: float
    key: Key
    numerals: tuple[str, ...]
    repeats: int


@dataclass(frozen=True)
class _Step:
    start_time: float
    end_time: float
    root: int
    triad: _Triad


@dataclass(frozen=True)
class _Pass:
    """One pass of a pattern: chords `start` up to, not including, `end` of a run."""

    name: PatternName
    numerals: tuple[str, ...]
    start: int
    end: int


def find_patterns(
    chords: Sequence[ChordEvent], keys: Sequence[KeyStretch]
) -> tuple[PatternMatch, ...]:
    """The named progressions in the Simple view's chords, in time order."""
    matches: list[PatternMatch] = []
    for stretch in keys:
        inside = [c for c in chords if stretch.start_time <= c.start_time < stretch.end_time]
        for run in _runs(inside):
            matches.extend(_match_run(run, stretch.key))
    return tuple(matches)


def _runs(chords: Sequence[ChordEvent]) -> list[list[_Step]]:
    """The chords as steps, split at silences, with held and sus chords joined."""
    runs: list[list[_Step]] = []
    for chord in chords:
        step = _Step(
            chord.start_time, chord.end_time, chord.root_pitch_class, _triad(chord.quality)
        )
        if not runs or runs[-1][-1].end_time != step.start_time:
            runs.append([step])
            continue
        last = runs[-1][-1]
        if last.root == step.root and (
            last.triad == step.triad or "sus" in (last.triad, step.triad)
        ):
            triad = step.triad if last.triad == "sus" else last.triad
            runs[-1][-1] = replace(last, end_time=step.end_time, triad=triad)
        else:
            runs[-1].append(step)
    return runs


def _triad(quality: str) -> _Triad:
    intervals = QUALITY_INTERVALS[quality]
    if 4 in intervals:
        return "major"
    if 3 in intervals:
        return "minor" if 7 in intervals else "diminished"
    return "sus"


def _match_run(run: Sequence[_Step], key: Key) -> Iterator[PatternMatch]:
    names = _NUMERALS[key.mode]
    numerals = [names.get(((s.root - key.tonic_pitch_class) % 12, s.triad), "?") for s in run]
    passes = _drop_overlaps(_all_passes(numerals, key.mode))
    groups: list[list[_Pass]] = []
    for each in passes:
        if groups and _follows(each, groups[-1][-1]):
            groups[-1].append(each)
        else:
            groups.append([each])
    for group in groups:
        first, last = group[0], group[-1]
        yield PatternMatch(
            name=first.name,
            start_time=run[first.start].start_time,
            end_time=run[last.end - 1].end_time,
            key=key,
            numerals=first.numerals,
            repeats=len(group),
        )


def _all_passes(numerals: Sequence[str], mode: str) -> list[_Pass]:
    passes = []
    for pattern, name in _PATTERNS[mode].items():
        wanted = tuple(pattern.split())
        for start in range(len(numerals) - len(wanted) + 1):
            end = start + len(wanted)
            if tuple(numerals[start:end]) == wanted:
                passes.append(_Pass(name, wanted, start, end))
    return passes


def _drop_overlaps(passes: Sequence[_Pass]) -> list[_Pass]:
    """The passes to keep, in order: longest first, then leftmost.

    Different patterns may share one chord; passes of the same pattern share none.
    """
    kept: list[_Pass] = []
    for candidate in sorted(passes, key=lambda p: (p.start - p.end, p.start)):
        if all(
            min(candidate.end, other.end) - max(candidate.start, other.start)
            <= (0 if candidate.name == other.name else 1)
            for other in kept
        ):
            kept.append(candidate)
    return sorted(kept, key=lambda p: p.start)


def _follows(later: _Pass, earlier: _Pass) -> bool:
    return later.start == earlier.end and later.numerals == earlier.numerals
