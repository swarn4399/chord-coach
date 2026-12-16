"""The commit line that keeps chords already on screen from changing (ADR-0042)."""

from __future__ import annotations

from engine.analysis.stabilize import COMMIT_MARGIN_SECONDS, StableChart, stabilize
from engine.core.types import ChordEvent

C, F, G = 0, 5, 7


def _chord(start: float, end: float, root: int, quality: str = "maj") -> ChordEvent:
    return ChordEvent(start_time=start, end_time=end, root_pitch_class=root, quality=quality)


def test_chords_ending_a_margin_before_the_audio_end_are_committed() -> None:
    events = (_chord(0, 4, C), _chord(4, 8, F), _chord(8, 12, G))

    chart = stabilize(StableChart(), events, audio_seconds=8 + COMMIT_MARGIN_SECONDS)

    assert chart.committed == events[:2]
    assert chart.provisional == events[2:]
    assert chart.committed_until == 8
    assert chart.detailed == events


def test_committed_chords_survive_a_later_pass_that_disagrees() -> None:
    first = stabilize(StableChart(), (_chord(0, 4, C), _chord(4, 8, F)), audio_seconds=14)

    later = stabilize(first, (_chord(0, 4, G), _chord(4, 8, G), _chord(8, 20, G)), 20)

    assert later.committed[0] is first.committed[0]
    assert [e.root_pitch_class for e in later.detailed] == [C, G, G]


def test_a_chord_spanning_the_commit_line_is_cut_at_it() -> None:
    first = stabilize(StableChart(), (_chord(0, 4, C), _chord(4, 8, F)), audio_seconds=14)

    later = stabilize(first, (_chord(0, 9, C),), audio_seconds=15)

    assert [(e.start_time, e.end_time) for e in later.detailed] == [(0, 4), (4, 9)]


def test_the_simple_view_does_not_merge_across_the_commit_line() -> None:
    # Detailed C then C7 would merge into one Simple C (ADR-0031), but C is committed.
    first = stabilize(StableChart(), (_chord(0, 4, C), _chord(4, 8, C, "7")), audio_seconds=14)

    later = stabilize(first, (_chord(0, 4, C), _chord(4, 8, C, "7")), audio_seconds=30)

    assert later.committed_simple[0] is first.committed_simple[0]
    assert [(e.start_time, e.end_time) for e in later.simple] == [(0, 4), (4, 8)]


def test_the_commit_line_never_moves_back() -> None:
    first = stabilize(StableChart(), (_chord(0, 4, C),), audio_seconds=14)

    later = stabilize(first, (), audio_seconds=15)

    assert later.committed == first.committed
    assert later.committed_until == 4
    assert later.provisional == ()


def test_an_empty_pass_gives_an_empty_chart() -> None:
    assert stabilize(StableChart(), (), audio_seconds=5) == StableChart()
