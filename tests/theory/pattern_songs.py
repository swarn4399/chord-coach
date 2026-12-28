"""Short made-up songs for the pattern tests (task 5.3)."""

from __future__ import annotations

from engine.analysis.vocab import parse_chord_label
from engine.core.types import ChordEvent, Key
from engine.theory.numerals import key_stretch
from engine.theory.patterns import PatternMatch, find_patterns

C_MAJOR = Key(tonic_pitch_class=0, mode="major")
A_MINOR = Key(tonic_pitch_class=9, mode="minor")


def chords(song: str) -> list[ChordEvent]:
    """2 s chords from "D:min7 G C"; an N is 2 s of silence."""
    events = []
    for index, label in enumerate(song.split()):
        parsed = parse_chord_label(label)
        if parsed is not None:
            root, quality = parsed
            start = 2.0 * index
            events.append(
                ChordEvent(
                    start_time=start, end_time=start + 2, root_pitch_class=root, quality=quality
                )
            )
    return events


def matches(key: Key, song: str) -> tuple[PatternMatch, ...]:
    events = chords(song)
    return find_patterns(events, [key_stretch(0.0, events[-1].end_time, key)])


def found(key: Key, song: str) -> list[tuple[str, str, int]]:
    """Each match's name, numerals and repeats."""
    return [(m.name, " ".join(m.numerals), m.repeats) for m in matches(key, song)]
