"""A song's keys over time, from its chords (ADR-0057, ADR-0058).

1. Each chord scores against each of the 24 keys: its length in seconds x log P(its type
   and its root above the tonic | the key's mode), from a table learned from annotated
   songs (engine/theory/chord_key_table.py, `make train-key`).
2. Best path: one key per chord, maximising the summed score minus `change_penalty` per
   key change. Viterbi finds it exactly.
3. Stretches: neighbouring chords in the same key merge.

The settings are a `KeyDetector` so the key eval (eval/key.py) can tune them;
`DEFAULT_DETECTOR` is the combination that won there.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
import numpy.typing as npt

from engine.core.types import ChordEvent, Key, KeyStretch
from engine.theory import chord_key_table
from engine.theory.chords import chord_notes, chord_type
from engine.theory.numerals import key_stretch

Matrix = npt.NDArray[np.float64]


@dataclass(frozen=True)
class ChordKeyTable:
    """log P(chord | mode) for a key's chords (ADR-0058), learned by `make train-key`.

    One row per root, counted in semitones above the tonic; one column per type in
    `CHORD_TYPES`.
    """

    major: tuple[tuple[float, ...], ...]
    minor: tuple[tuple[float, ...], ...]


@dataclass(frozen=True)
class KeyDetector:
    table: ChordKeyTable
    change_penalty: float  # how much better a new key must score, in log P x seconds


@dataclass(frozen=True)
class NoteSpan:
    """Notes sounding from `start_time` to `end_time`: a chord, read by the app or the eval."""

    start_time: float
    end_time: float
    root: int
    notes: frozenset[int]


LEARNED_TABLE: Final = ChordKeyTable(chord_key_table.MAJOR, chord_key_table.MINOR)

# The settings the key eval picked (ADR-0058).
DEFAULT_DETECTOR: Final = KeyDetector(LEARNED_TABLE, change_penalty=24.0)

_KEYS: Final = tuple(
    Key(tonic_pitch_class=tonic, mode=mode) for mode in ("major", "minor") for tonic in range(12)
)


def detect_keys(
    events: Sequence[ChordEvent], detector: KeyDetector = DEFAULT_DETECTOR
) -> tuple[KeyStretch, ...]:
    """The key stretches of a time-ordered chart; empty when there are no chords."""
    return find_keys(note_spans(events), detector)


def note_spans(events: Sequence[ChordEvent]) -> list[NoteSpan]:
    """A chart's chords as note spans."""
    return [NoteSpan(e.start_time, e.end_time, e.root_pitch_class, chord_notes(e)) for e in events]


def find_keys(
    spans: Sequence[NoteSpan], detector: KeyDetector = DEFAULT_DETECTOR
) -> tuple[KeyStretch, ...]:
    """The key stretches of time-ordered note spans; spans without notes are skipped."""
    sounding = [span for span in spans if span.notes]
    if not sounding:
        return ()
    return key_path(sounding, table_scores(sounding, detector.table), detector.change_penalty)


def table_scores(spans: Sequence[NoteSpan], table: ChordKeyTable) -> Matrix:
    """Each span's seconds x log P(its type and root | each key) (columns: `_KEYS`)."""
    seconds = np.array([span.end_time - span.start_time for span in spans])
    roots = np.array([span.root for span in spans])
    types = np.array([chord_type(span.root, span.notes) for span in spans])
    tables = np.array([table.major, table.minor])  # mode, relative root, type
    modes = np.array([0 if key.mode == "major" else 1 for key in _KEYS])
    tonics = np.array([key.tonic_pitch_class for key in _KEYS])
    relative = (roots[:, np.newaxis] - tonics) % 12
    scores: Matrix = tables[modes, relative, types[:, np.newaxis]] * seconds[:, np.newaxis]
    return scores


def key_path(
    spans: Sequence[NoteSpan], scores: Matrix, change_penalty: float
) -> tuple[KeyStretch, ...]:
    """The stretches of the best path through per-span key scores (columns: `_KEYS`).

    The key eval also runs 5.1's template scores through it, for comparison.
    """
    return _stretches(spans, _best_path(scores, change_penalty))


def key_columns() -> tuple[Key, ...]:
    """The keys in score-column order: C major ... B major, then C minor ... B minor."""
    return _KEYS


def _best_path(scores: Matrix, change_penalty: float) -> list[int]:
    """The key index per span maximising the summed score minus a penalty per change.

    A tie keeps the current key, then goes to the first key in `_KEYS`.
    """
    total = scores[0].copy()
    came_from = []
    stay = np.arange(len(_KEYS))
    for row in scores[1:]:
        best = int(np.argmax(total))
        switch = total[best] - change_penalty
        came_from.append(np.where(total >= switch, stay, best))
        total = np.maximum(total, switch) + row
    path = [int(np.argmax(total))]
    for back in reversed(came_from):
        path.append(int(back[path[-1]]))
    return path[::-1]


def _stretches(spans: Sequence[NoteSpan], path: Sequence[int]) -> tuple[KeyStretch, ...]:
    """Neighbouring spans in the same key, merged; each stretch runs to the next one."""
    stretches = []
    first = 0
    for index in range(1, len(spans) + 1):
        if index < len(spans) and path[index] == path[first]:
            continue
        end = spans[index].start_time if index < len(spans) else spans[-1].end_time
        stretches.append(key_stretch(spans[first].start_time, end, _KEYS[path[first]]))
        first = index
    return tuple(stretches)
