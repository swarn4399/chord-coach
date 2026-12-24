"""Key detection from chords, with the learned chord-in-key table (ADR-0057, ADR-0058)."""

from __future__ import annotations

import math

from engine.core.types import ChordEvent, Key, KeyStretch
from engine.theory.key import (
    DEFAULT_DETECTOR,
    LEARNED_TABLE,
    KeyDetector,
    NoteSpan,
    detect_keys,
    find_keys,
)

C, D, E, F, G, A, B_FLAT = 0, 2, 4, 5, 7, 9, 10
C_MAJOR = Key(tonic_pitch_class=C, mode="major")
D_MAJOR = Key(tonic_pitch_class=D, mode="major")
A_MINOR = Key(tonic_pitch_class=A, mode="minor")


def _progression(*chords: tuple[int, str, float], start: float = 0.0) -> list[ChordEvent]:
    """Back-to-back chords, each (root, quality, seconds)."""
    events = []
    for root, quality, seconds in chords:
        events.append(
            ChordEvent(
                start_time=start, end_time=start + seconds, root_pitch_class=root, quality=quality
            )
        )
        start += seconds
    return events


def _cadence(tonic: int, bars: int = 4) -> tuple[tuple[int, str, float], ...]:
    """I IV V7 I in a major key, `bars` times over, 2 seconds a chord."""
    once = ((tonic, "maj", 2.0), ((tonic + 5) % 12, "maj", 2.0), ((tonic + 7) % 12, "7", 2.0))
    return (*once, (tonic, "maj", 2.0)) * bars


def _keys(chords: list[ChordEvent], detector: KeyDetector = DEFAULT_DETECTOR) -> list[Key]:
    return [stretch.key for stretch in detect_keys(chords, detector)]


def test_a_progression_in_one_key_is_one_stretch_over_all_its_chords() -> None:
    chords = _progression(*_cadence(C))

    assert detect_keys(chords) == (KeyStretch(start_time=0, end_time=32, key=C_MAJOR),)


def test_a_minor_progression_with_its_raised_dominant_is_minor() -> None:
    chords = _progression((A, "min", 4), (D, "min", 2), (E, "7", 2), (A, "min", 4))

    assert _keys(chords) == [A_MINOR]


def test_a_dominant_7th_points_to_the_key_it_resolves_to() -> None:
    chords = _progression(*((G, "7", 2.0), (C, "maj", 2.0)) * 4)

    assert _keys(chords) == [C_MAJOR]  # not G major, where G7 would be the tonic


def test_a_modulation_splits_the_song_where_the_new_key_starts() -> None:
    chords = _progression(*_cadence(C), *_cadence(D))

    stretches = detect_keys(chords)

    assert [stretch.key for stretch in stretches] == [C_MAJOR, D_MAJOR]
    assert abs(stretches[1].start_time - 32) <= 4  # within two chords of the change
    assert stretches[1].end_time == 64


def test_one_borrowed_chord_does_not_change_the_key() -> None:
    chords = _progression(*_cadence(C, bars=2), (B_FLAT, "maj", 2.0), *_cadence(C, bars=2))

    assert _keys(chords) == [C_MAJOR]


def test_without_a_change_penalty_the_key_follows_every_chord() -> None:
    jumpy = KeyDetector(LEARNED_TABLE, change_penalty=0.0)
    chords = _progression(*_cadence(C), *_cadence(D))

    assert len(detect_keys(chords, jumpy)) > len(detect_keys(chords))


def test_an_endless_change_penalty_gives_one_key_for_the_whole_song() -> None:
    one_key = KeyDetector(LEARNED_TABLE, change_penalty=math.inf)
    chords = _progression(*_cadence(C, bars=3), *_cadence(D, bars=1))

    assert _keys(chords, one_key) == [C_MAJOR]


def test_spans_without_notes_are_skipped_and_the_stretch_covers_the_gap() -> None:
    spans = [
        NoteSpan(0.0, 4.0, C, frozenset({C, E, G})),
        NoteSpan(4.0, 6.0, C, frozenset()),
        NoteSpan(6.0, 8.0, G, frozenset({G, 11, D, F})),
        NoteSpan(8.0, 12.0, C, frozenset({C, E, G})),
    ]

    assert find_keys(spans) == (KeyStretch(start_time=0, end_time=12, key=C_MAJOR),)


def test_no_chords_give_no_keys() -> None:
    assert detect_keys([]) == ()
    assert find_keys([NoteSpan(0.0, 1.0, C, frozenset())]) == ()
