"""A song's keys over time, from its chords (ADR-0057).

Three steps:

1. Local fit: for each chord, the chords within `window` seconds around its middle give
   a 12-note profile (each note counted for as long as it sounds), correlated with all
   24 keys' templates (the Krumhansl-Schmuckler method).
2. Best path: one key per chord, maximising the summed fit (each chord's weighted by its
   length) minus `change_penalty` per key change. Viterbi finds it exactly.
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
from engine.theory.chords import chord_notes

Matrix = npt.NDArray[np.float64]


@dataclass(frozen=True)
class KeyTemplate:
    """How strongly each scale degree belongs to a key, tonic first."""

    name: str
    major: tuple[float, ...]
    minor: tuple[float, ...]


@dataclass(frozen=True)
class KeyDetector:
    template: KeyTemplate
    window: float  # seconds of chords around each chord that judge its key
    change_penalty: float  # how much better a new key must fit, in fit x seconds


@dataclass(frozen=True)
class NoteSpan:
    """Notes sounding from `start_time` to `end_time`: a chord, read by the app or the eval."""

    start_time: float
    end_time: float
    notes: frozenset[int]


KRUMHANSL_KESSLER: Final = KeyTemplate(
    "Krumhansl-Kessler",
    major=(6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88),
    minor=(6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17),
)

# Albrecht and Shanahan's, from a corpus of 490 pieces (Music Perception, 2013).
ALBRECHT_SHANAHAN: Final = KeyTemplate(
    "Albrecht-Shanahan",
    major=(0.238, 0.006, 0.111, 0.006, 0.137, 0.094, 0.016, 0.214, 0.009, 0.080, 0.008, 0.081),
    minor=(0.220, 0.006, 0.104, 0.123, 0.019, 0.103, 0.012, 0.214, 0.062, 0.022, 0.061, 0.052),
)

# The settings the key eval picked (ADR-0057).
DEFAULT_DETECTOR: Final = KeyDetector(ALBRECHT_SHANAHAN, window=30.0, change_penalty=8.0)

_KEYS: Final = tuple(
    Key(tonic_pitch_class=tonic, mode=mode) for mode in ("major", "minor") for tonic in range(12)
)


def detect_keys(
    events: Sequence[ChordEvent], detector: KeyDetector = DEFAULT_DETECTOR
) -> tuple[KeyStretch, ...]:
    """The key stretches of a time-ordered chart; empty when there are no chords."""
    spans = [NoteSpan(e.start_time, e.end_time, chord_notes(e)) for e in events]
    return find_keys(spans, detector)


def find_keys(
    spans: Sequence[NoteSpan], detector: KeyDetector = DEFAULT_DETECTOR
) -> tuple[KeyStretch, ...]:
    """The key stretches of time-ordered note spans; spans without notes are skipped."""
    sounding = [span for span in spans if span.notes]
    if not sounding:
        return ()
    seconds = np.array([span.end_time - span.start_time for span in sounding])
    fits = _local_fits(sounding, detector) * seconds[:, np.newaxis]
    return _stretches(sounding, _best_path(fits, detector.change_penalty))


def _local_fits(spans: Sequence[NoteSpan], detector: KeyDetector) -> Matrix:
    """Each span's correlation with each key (rows: spans, columns: `_KEYS`)."""
    starts = np.array([span.start_time for span in spans])
    ends = np.array([span.end_time for span in spans])
    notes = np.zeros((len(spans), 12))
    for row, span in enumerate(spans):
        notes[row, sorted(span.notes)] = 1.0
    middles = (starts + ends) / 2
    low = middles[:, np.newaxis] - detector.window / 2
    high = middles[:, np.newaxis] + detector.window / 2
    overlap = np.minimum(ends, high) - np.maximum(starts, low)  # rows: judged, columns: judging
    profiles = np.clip(overlap, 0.0, None) @ notes
    return _standardize(profiles) @ _standardize(_key_weights(detector.template)).T


def _key_weights(template: KeyTemplate) -> Matrix:
    """The template turned to each key's tonic, one row per key in `_KEYS`."""
    weights = {"major": template.major, "minor": template.minor}
    return np.array([np.roll(weights[k.mode], k.tonic_pitch_class) for k in _KEYS])


def _standardize(rows: Matrix) -> Matrix:
    """Rows centred and scaled so a dot product of two is their correlation."""
    centred = rows - rows.mean(axis=1, keepdims=True)
    result: Matrix = centred / np.linalg.norm(centred, axis=1, keepdims=True)
    return result


def _best_path(fits: Matrix, change_penalty: float) -> list[int]:
    """The key index per span maximising the summed fit minus a penalty per change.

    A tie keeps the current key, then goes to the first key in `_KEYS`.
    """
    total = fits[0].copy()
    came_from = []
    stay = np.arange(len(_KEYS))
    for row in fits[1:]:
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
        stretches.append(
            KeyStretch(start_time=spans[first].start_time, end_time=end, key=_KEYS[path[first]])
        )
        first = index
    return tuple(stretches)
