"""Task 3.4's gate: repeated sections found in synthetic charts (ADR-0045).

Charts are built on a steady half-second beat, one chord per bar of four beats, so a
section of eight bars is 32 beats (16 s), and the 8 s minimum is 16 beats.
"""

from __future__ import annotations

import pytest

from engine.analysis.sections import MIN_SECTION_SECONDS, find_sections
from engine.core.types import ChordEvent, Section

BEAT = 0.5
BAR = 4

C, G, AM, F, DM, E, BB, EB = (
    (0, "maj"),
    (7, "maj"),
    (9, "min"),
    (5, "maj"),
    (2, "min"),
    (4, "maj"),
    (10, "maj"),
    (3, "maj"),
)
# Eight bars each, and no bar in the same place in both.
VERSE = [C, G, AM, F, C, G, F, C]
BRIDGE = [F, DM, E, AM, BB, EB, DM, G]


def _chart(bars: list[tuple[int, str]]) -> tuple[list[ChordEvent], list[float]]:
    """Events for one chord per bar (neighbours with the same chord merged), and the beats."""
    events: list[ChordEvent] = []
    for i, (root, quality) in enumerate(bars):
        start, end = i * BAR * BEAT, (i + 1) * BAR * BEAT
        last = events[-1] if events else None
        if last and (last.root_pitch_class, last.quality) == (root, quality):
            events[-1] = last.model_copy(update={"end_time": end})
        else:
            events.append(
                ChordEvent(start_time=start, end_time=end, root_pitch_class=root, quality=quality)
            )
    beats = [i * BEAT for i in range(len(bars) * BAR + 1)]
    return events, beats


def _shape(sections: tuple[Section, ...]) -> list[tuple[str, float, float]]:
    return [(s.label, s.start_time, s.end_time) for s in sections]


def test_aaba_is_found() -> None:
    events, beats = _chart(VERSE + VERSE + BRIDGE + VERSE)

    assert _shape(find_sections(events, beats)) == [
        ("A", 0.0, 16.0),
        ("A", 16.0, 32.0),
        ("B", 32.0, 48.0),
        ("A", 48.0, 64.0),
    ]


def test_aaba_survives_one_wrong_chord_in_a_repeat() -> None:
    misheard = [*VERSE[:5], DM, *VERSE[6:]]
    events, beats = _chart(VERSE + misheard + BRIDGE + VERSE)

    assert [s.label for s in find_sections(events, beats)] == ["A", "A", "B", "A"]


def test_the_repeat_covering_most_of_the_song_wins_over_the_longest() -> None:
    # The second half repeats the first, but the verse comes back six times.
    half = VERSE + VERSE + BRIDGE + VERSE
    events, beats = _chart(half + half)

    labels = [s.label for s in find_sections(events, beats)]

    assert labels == ["A", "A", "B", "A", "A", "A", "B", "A"]


def test_a_chart_with_no_repeats_is_one_section() -> None:
    events, beats = _chart(VERSE + BRIDGE)

    assert _shape(find_sections(events, beats)) == [("A", 0.0, 32.0)]


def test_a_short_gap_joins_the_section_before_it() -> None:
    # Two bars (8 beats) of turnaround after the first verse: too short to be a section.
    events, beats = _chart([*VERSE, DM, E, *VERSE])

    assert _shape(find_sections(events, beats)) == [("A", 0.0, 20.0), ("A", 20.0, 36.0)]


def test_a_short_intro_joins_the_first_section() -> None:
    events, beats = _chart([BB, EB, *VERSE, *VERSE])

    assert _shape(find_sections(events, beats)) == [("A", 0.0, 20.0), ("A", 20.0, 36.0)]


def test_a_chart_shorter_than_a_section_is_one_section() -> None:
    events, beats = _chart([C, G])
    assert beats[-1] < MIN_SECTION_SECONDS

    assert _shape(find_sections(events, beats)) == [("A", 0.0, 4.0)]


def test_an_edge_moves_to_a_chord_change_within_a_beat() -> None:
    events, beats = _chart(VERSE + BRIDGE + VERSE)
    # The tracked beats run slightly behind the chord changes.
    late = [t + 0.1 for t in beats]

    assert _shape(find_sections(events, late)) == [
        ("A", 0.0, 16.0),
        ("B", 16.0, 32.0),
        ("A", 32.0, 48.0),
    ]


def test_an_edge_inside_a_held_chord_stays_on_the_beat() -> None:
    # The verse ends and starts on C, so one C runs from 14 s to 18 s across the edge.
    events, beats = _chart(VERSE + VERSE)
    late = [t + 0.1 for t in beats]

    assert _shape(find_sections(events, late)) == [("A", 0.0, 16.1), ("A", 16.1, 32.0)]


@pytest.mark.parametrize("beats", [[], [0.0]])
def test_no_beat_grid_means_no_sections(beats: list[float]) -> None:
    events, _ = _chart(VERSE)
    assert find_sections(events, beats) == ()


def test_an_empty_chart_has_no_sections() -> None:
    assert find_sections([], [0.0, 0.5, 1.0]) == ()
