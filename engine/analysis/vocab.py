"""Chord vocabulary: label parsing, the controlled quality taxonomy, and the Simple view.

`parse_chord_label` turns a model's label string into `ChordEvent`'s pitch-class fields
(task 1.3); `to_harte_label` turns them back for scoring (task 1.5) and `chord_symbol`
writes them for players (task 1.7). `simplify` is
the Simple/Detailed reducer (task 1.4, ADR-0005, ADR-0026): Detailed is the full
`ChordEvent` sequence as segmented; Simple keeps triads and 7ths only, drops passing
chords, and merges neighbours that become identical. A Simple chord's suggestions for a
fix come from the longest Detailed chord under it (ADR-0054).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from engine.core.types import ChordAlternative, ChordEvent

# Matches BTC's root naming (utils/mir_eval_modules.py's root_list in vendor/btc/) -
# 0=C through 11=B, the same convention core/types.py's ChordEvent.root_pitch_class
# and the Transpose seam in §5 of the roadmap use.
_ROOT_PITCH_CLASS: dict[str, int] = {
    "C": 0,
    "C#": 1,
    "D": 2,
    "D#": 3,
    "E": 4,
    "F": 5,
    "F#": 6,
    "G": 7,
    "G#": 8,
    "A": 9,
    "A#": 10,
    "B": 11,
}

_ROOT_NAME: dict[int, str] = {pitch_class: name for name, pitch_class in _ROOT_PITCH_CLASS.items()}

# Chordino spells these three roots as flats (nnls-chroma's chromamethods.cpp notenames).
_FLAT_ROOT_PITCH_CLASS: dict[str, int] = {"Eb": 3, "Ab": 8, "Bb": 10}

# Labels meaning "no chord" (silence) or "unclassifiable" in BTC's large vocabulary.
NO_CHORD_LABELS = frozenset({"N", "X"})


def parse_chord_label(label: str) -> tuple[int, str] | None:
    """Parses a chord label like "C:maj7" or a bare root ("C", meaning "C:maj").

    Returns `(root_pitch_class, quality)`, or `None` for `NO_CHORD_LABELS` - callers
    (`segment()`) treat `None` as "no `ChordEvent` for this stretch", not an error.
    A slash bass ("Eb:min7/b3") is dropped: no model output carries a bass yet
    (ADR-0028).
    """
    if label in NO_CHORD_LABELS:
        return None
    chord, _, _bass = label.partition("/")
    root_name, _, quality = chord.partition(":")
    quality = quality or "maj"
    root = _ROOT_PITCH_CLASS.get(root_name)
    if root is None:
        root = _FLAT_ROOT_PITCH_CLASS[root_name]
    return root, quality


def to_harte_label(event: ChordEvent) -> str:
    """The Harte-syntax label for an event's root and quality, e.g. "C#:maj7".

    The inverse of `parse_chord_label` for the eval harness (task 1.5). Bass notes are
    not written: no model sets `bass_pitch_class` yet (ADR-0027).
    """
    return f"{_ROOT_NAME[event.root_pitch_class]}:{event.quality}"


# Every quality a `ChordEvent` may carry, mapped to its Simple-view reduction. BTC's
# large vocabulary emits exactly the first 14 (utils/mir_eval_modules.py's quality_list
# in vendor/btc/); the 9th/11th/13th rows are Harte shorthands that other label sources
# (Chordino, eval annotations) produce. Simple = triads and 7ths (ADR-0005): an added 6th
# reduces to its triad, an extension reduces to the 7th chord underneath it.
SIMPLE_QUALITY: Final[dict[str, str]] = {
    "maj": "maj",
    "min": "min",
    "dim": "dim",
    "aug": "aug",
    "sus2": "sus2",
    "sus4": "sus4",
    "maj6": "maj",
    "min6": "min",
    "7": "7",
    "maj7": "maj7",
    "min7": "min7",
    "minmaj7": "minmaj7",
    "dim7": "dim7",
    "hdim7": "hdim7",
    "9": "7",
    "maj9": "maj7",
    "min9": "min7",
    "11": "7",
    "min11": "min7",
    "13": "7",
    "maj13": "maj7",
    "min13": "min7",
}

QUALITIES: Final[frozenset[str]] = frozenset(SIMPLE_QUALITY)

# The triad under each Simple-view quality. Touching same-root chords with the same triad
# (Fm <-> Fm7, A# <-> A#7) are one held chord flickering over its 7th, and merge into the
# triad (ADR-0031).
_TRIAD: Final[dict[str, str]] = {
    "maj": "maj",
    "min": "min",
    "dim": "dim",
    "aug": "aug",
    "sus2": "sus2",
    "sus4": "sus4",
    "7": "maj",
    "maj7": "maj",
    "min7": "min",
    "minmaj7": "min",
    "dim7": "dim",
    "hdim7": "dim",
}

# How each quality is written in a chord symbol for players ("Am7", "Bm7b5"), task 1.7.
_SYMBOL_SUFFIX: Final[dict[str, str]] = {
    "maj": "",
    "min": "m",
    "dim": "dim",
    "aug": "aug",
    "sus2": "sus2",
    "sus4": "sus4",
    "maj6": "6",
    "min6": "m6",
    "7": "7",
    "maj7": "maj7",
    "min7": "m7",
    "minmaj7": "m(maj7)",
    "dim7": "dim7",
    "hdim7": "m7b5",
    "9": "9",
    "maj9": "maj9",
    "min9": "m9",
    "11": "11",
    "min11": "m11",
    "13": "13",
    "maj13": "maj13",
    "min13": "m13",
}


def chord_symbol(event: ChordEvent) -> str:
    """A player-facing chord symbol such as "Am7" or "F#".

    Roots are always spelled with sharps; key-aware spelling (Db vs C#) is the theory
    layer's job (Slice 5).
    """
    return _ROOT_NAME[event.root_pitch_class] + _SYMBOL_SUFFIX[event.quality]


def simplify(events: Sequence[ChordEvent]) -> tuple[ChordEvent, ...]:
    """The Simple view of a time-ordered `ChordEvent` sequence.

    Passing chords are dropped; the chord before one stretches over it if the two touch.
    Every remaining event's quality is reduced via `SIMPLE_QUALITY` and its bass (slash)
    note is cleared. Touching events that end up the same chord merge into one, with a
    duration-weighted mean confidence; touching same-root events that differ only by a
    7th merge into their triad (ADR-0031). Each Simple chord's alternatives are those of
    the longest Detailed chord under it, reduced the same way, without repeats or the
    Simple chord itself.
    """
    simple: list[ChordEvent] = []
    for event in events:
        touching = simple[-1] if simple and _touches(simple[-1], event) else None
        if event.is_passing:
            if touching is not None:
                simple[-1] = touching.model_copy(update={"end_time": event.end_time})
            continue
        reduced = event.model_copy(
            update={"quality": SIMPLE_QUALITY[event.quality], "bass_pitch_class": None}
        )
        if touching is not None and _same_triad(touching, reduced):
            simple[-1] = _merge(touching, reduced)
        else:
            simple.append(reduced)
    return tuple(
        event.model_copy(update={"alternatives": _simple_alternatives(event, events)})
        for event in simple
    )


def longest_under(events: Sequence[ChordEvent], start: float, end: float) -> ChordEvent | None:
    """The event covering the most of start..end, the earliest on a tie; None if none does."""
    best, best_overlap = None, 0.0
    for event in events:
        overlap = min(event.end_time, end) - max(event.start_time, start)
        if overlap > best_overlap:
            best, best_overlap = event, overlap
    return best


def _simple_alternatives(
    simple: ChordEvent, detailed: Sequence[ChordEvent]
) -> tuple[ChordAlternative, ...]:
    source = longest_under(detailed, simple.start_time, simple.end_time)
    if source is None:
        return ()
    offered: list[ChordAlternative] = []
    seen = {(simple.root_pitch_class, simple.quality)}
    for alternative in source.alternatives:
        reduced = alternative.model_copy(update={"quality": SIMPLE_QUALITY[alternative.quality]})
        if (reduced.root_pitch_class, reduced.quality) not in seen:
            seen.add((reduced.root_pitch_class, reduced.quality))
            offered.append(reduced)
    return tuple(offered)


def _touches(earlier: ChordEvent, later: ChordEvent) -> bool:
    return earlier.end_time == later.start_time  # segment() makes touching events meet exactly


def _same_triad(a: ChordEvent, b: ChordEvent) -> bool:
    return a.root_pitch_class == b.root_pitch_class and _TRIAD[a.quality] == _TRIAD[b.quality]


def _merge(earlier: ChordEvent, later: ChordEvent) -> ChordEvent:
    """One event spanning both; differing qualities (a 7th flicker) become the triad."""
    quality = earlier.quality if earlier.quality == later.quality else _TRIAD[earlier.quality]
    confidence = None
    if earlier.confidence is not None and later.confidence is not None:
        earlier_s = earlier.end_time - earlier.start_time
        later_s = later.end_time - later.start_time
        confidence = (earlier.confidence * earlier_s + later.confidence * later_s) / (
            earlier_s + later_s
        )
    return earlier.model_copy(
        update={"end_time": later.end_time, "confidence": confidence, "quality": quality}
    )
