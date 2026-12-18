"""Repeated-section detection: a finished Simple chart + beats -> lettered sections.

The chart is laid on the beat grid, one chord per beat. Two stretches match if their
chords agree beat by beat on at least `MATCH_FRACTION` of the beats. Among all stretches
of at least `MIN_SECTION_SECONDS`, the one whose other matches cover the most of the song
becomes a section, and every match gets its letter; then the same again on what's left.
What never repeats fills the gaps with letters of its own, so the whole song is covered.
Letters go in order of first appearance (ADR-0045).

"Covers the most" rather than "longest": in a song whose second half repeats its first,
the longest repeat is half the song, but the verse that comes back six times covers more.
"""

from __future__ import annotations

import bisect
import itertools
import math
import statistics
import string
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Final

import numpy as np
from numpy.typing import NDArray

from engine.core.types import ChordEvent, Section

# Tuned on six eval songs (ADR-0045). The minimum is in seconds, not beats, because the
# beat tracker often counts at double tempo.
MIN_SECTION_SECONDS: Final[float] = 8.0
MATCH_FRACTION: Final[float] = 0.85

_NO_CHORD: Final[int] = -1


@dataclass(frozen=True)
class _Span:
    """Beats `start` to `end` (exclusive), in group `group`: same group, same letter."""

    start: int
    end: int
    group: int


@dataclass(frozen=True)
class _Repeat:
    """A window length and the starts of its matching windows, first one the reference."""

    length: int
    starts: tuple[int, ...]
    score: int


def find_sections(events: Sequence[ChordEvent], beat_times: Sequence[float]) -> tuple[Section, ...]:
    """The sections of a finished Simple chart, covering it from the first beat to the last."""
    if not events or len(beat_times) < 2:
        return ()
    beat_period = statistics.median(b - a for a, b in itertools.pairwise(beat_times))
    min_beats = max(1, round(MIN_SECTION_SECONDS / beat_period))
    codes = _chord_per_beat(events, beat_times)
    spans = _cover(_repeated_spans(codes, min_beats), len(codes), min_beats)
    return _to_sections(spans, events, beat_times, beat_period)


def _chord_per_beat(events: Sequence[ChordEvent], beat_times: Sequence[float]) -> NDArray[np.int64]:
    """One code per beat: the chord overlapping it most, or `_NO_CHORD` in a gap."""
    ids: dict[tuple[int, str], int] = {}
    codes = np.full(len(beat_times) - 1, _NO_CHORD, dtype=np.int64)
    for beat, (start, end) in enumerate(itertools.pairwise(beat_times)):
        best: ChordEvent | None = None
        best_overlap = 0.0
        for event in events:
            overlap = min(end, event.end_time) - max(start, event.start_time)
            if overlap > best_overlap:
                best, best_overlap = event, overlap
        if best is not None:
            codes[beat] = ids.setdefault((best.root_pitch_class, best.quality), len(ids))
    return codes


def _repeated_spans(codes: NDArray[np.int64], min_beats: int) -> list[_Span]:
    """Every match of every repeat, best-covering repeat first; each beat in one at most."""
    matches_from = _diagonal_suffix_sums(codes)
    free = np.ones(len(codes), dtype=bool)
    spans: list[_Span] = []
    group = 0
    while (repeat := _best_repeat(matches_from, free, min_beats)) is not None:
        for start in repeat.starts:
            free[start : start + repeat.length] = False
            spans.append(_Span(start, start + repeat.length, group))
        group += 1
    return spans


def _diagonal_suffix_sums(codes: NDArray[np.int64]) -> NDArray[np.int32]:
    """`[i, j]` counts the beats k >= 0 where beats i + k and j + k have the same chord.

    So windows `[i, i + n)` and `[j, j + n)` match on `[i, j] - [i + n, j + n]` beats, for
    every window length n at once.
    """
    n = len(codes)
    same = (codes[:, None] == codes[None, :]) & (codes != _NO_CHORD)[:, None]
    sums = np.zeros((n + 1, n + 1), dtype=np.int32)
    for i in range(n - 1, -1, -1):
        sums[i, :n] = same[i] + sums[i + 1, 1:]
    return sums


def _best_repeat(
    matches_from: NDArray[np.int32], free: NDArray[np.bool_], min_beats: int
) -> _Repeat | None:
    """The free window whose other free matches cover the most beats, or None."""
    n = len(free)
    free_prefix = np.concatenate(([0], np.cumsum(free)))
    free_beats = int(free.sum())
    best: _Repeat | None = None
    for length in range(min_beats, free_beats // 2 + 1):
        # The other matches can cover at most the free beats outside the window.
        if best is not None and free_beats - length <= best.score:
            break
        count = n - length + 1
        matches = matches_from[:count, :count] - matches_from[length:, length:]
        is_free = free_prefix[length:] - free_prefix[:-length] == length
        offset = np.abs(np.arange(count)[:, None] - np.arange(count)[None, :])
        candidate = (
            (matches >= math.ceil(MATCH_FRACTION * length))
            & is_free[:, None]
            & is_free[None, :]
            & (offset >= length)
        )
        bound = np.where(candidate, matches, 0).sum(axis=1)
        for start in np.flatnonzero(bound > (best.score if best else 0)).tolist():
            repeat = _matches_of(start, length, matches[start], candidate[start])
            if best is None or repeat.score > best.score:
                best = repeat
    return best


def _matches_of(
    start: int, length: int, matches: NDArray[np.int32], candidate: NDArray[np.bool_]
) -> _Repeat:
    """The window at `start` and its non-overlapping matches, best matches first."""
    chosen: list[int] = []
    for other in sorted(np.flatnonzero(candidate).tolist(), key=lambda j: (-matches[j], j)):
        if all(abs(other - taken) >= length for taken in chosen):
            chosen.append(other)
    score = int(sum(matches[j] for j in chosen))
    return _Repeat(length, (start, *chosen), score)


def _cover(repeats: list[_Span], beat_count: int, min_beats: int) -> list[_Span]:
    """The repeats plus the gaps between them, in order, covering every beat.

    A gap of `min_beats` or more is a section of its own; a shorter one joins the section
    before it (or after it, at the very start). A song too short for any of that is one
    section.
    """
    next_group = max((span.group for span in repeats), default=-1) + 1
    spans: list[_Span] = []
    covered = 0
    for repeat in [*sorted(repeats, key=lambda span: span.start), None]:
        gap_end = beat_count if repeat is None else repeat.start
        gap = gap_end - covered
        if gap >= min_beats or (gap > 0 and not spans and repeat is None):
            spans.append(_Span(covered, gap_end, next_group))
            next_group += 1
        elif gap > 0 and spans:
            spans[-1] = replace(spans[-1], end=gap_end)
        elif gap > 0 and repeat is not None:
            repeat = replace(repeat, start=covered)
        if repeat is not None:
            spans.append(repeat)
            covered = repeat.end
    return spans


def _to_sections(
    spans: list[_Span],
    events: Sequence[ChordEvent],
    beat_times: Sequence[float],
    beat_period: float,
) -> tuple[Section, ...]:
    """Spans as timed `Section`s, lettered by first appearance.

    An edge moves to a chord change within a beat of it. Where one chord runs on across
    the edge (a verse ending and the next starting on C), it stays on the beat.
    """
    changes = sorted({t for event in events for t in (event.start_time, event.end_time)})
    letters: dict[int, str] = {}
    sections: list[Section] = []
    for span in spans:
        start = _snap(changes, beat_times[span.start], beat_period)
        end = _snap(changes, beat_times[span.end], beat_period)
        if end > start:
            label = letters.setdefault(span.group, _letter(len(letters)))
            sections.append(Section(label=label, start_time=start, end_time=end))
    return tuple(sections)


def _snap(changes: Sequence[float], t: float, beat_period: float) -> float:
    i = bisect.bisect_left(changes, t)
    nearest = min(changes[max(i - 1, 0) : i + 1], key=lambda change: abs(change - t))
    return nearest if abs(nearest - t) <= beat_period else t


def _letter(index: int) -> str:
    """A, B, ... Z, then AA, BB, ... for a song with more than 26 different sections."""
    return string.ascii_uppercase[index % 26] * (index // 26 + 1)
