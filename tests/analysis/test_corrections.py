"""apply_corrections(): fixes replace the chart over their span (task 4.5, ADR-0054)."""

from __future__ import annotations

from datetime import UTC, datetime

from engine.analysis.corrections import apply_corrections
from engine.core.types import ChordAlternative, ChordEvent, Correction

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)

# C | passing Dm | G | Am, on the second.
CHART = (
    ChordEvent(start_time=0.0, end_time=1.0, root_pitch_class=0, quality="maj", confidence=0.9),
    ChordEvent(start_time=1.0, end_time=1.25, root_pitch_class=2, quality="min", is_passing=True),
    ChordEvent(
        start_time=1.25,
        end_time=2.0,
        root_pitch_class=7,
        quality="maj",
        alternatives=(ChordAlternative(root_pitch_class=4, quality="min", probability=0.2),),
    ),
    ChordEvent(start_time=2.0, end_time=3.0, root_pitch_class=9, quality="min"),
)


def _fix(start: float, end: float, root: int, quality: str) -> Correction:
    model = ChordEvent(start_time=start, end_time=end, root_pitch_class=0, quality="maj")
    corrected = ChordEvent(start_time=start, end_time=end, root_pitch_class=root, quality=quality)
    return Correction(analysis_id="a1", original=model, corrected=corrected, created_at=NOW)


def _spans(chart: tuple[ChordEvent, ...]) -> list[tuple[float, float, int, str]]:
    return [(e.start_time, e.end_time, e.root_pitch_class, e.quality) for e in chart]


def test_no_corrections_leave_the_chart_as_it_is() -> None:
    assert apply_corrections(CHART, []) == CHART


def test_a_fix_over_one_chord_relabels_it() -> None:
    fix = _fix(1.25, 2.0, 4, "min")

    chart = apply_corrections(CHART, [fix])

    assert _spans(chart)[2] == (1.25, 2.0, 4, "min")
    assert chart[2].id == fix.corrected.id
    assert chart[2].alternatives == ()
    assert chart[2].confidence is None
    assert len(chart) == len(CHART)


def test_a_fix_over_a_simple_chord_replaces_every_chord_under_it() -> None:
    chart = apply_corrections(CHART, [_fix(0.0, 2.0, 7, "7")])

    assert _spans(chart) == [(0.0, 2.0, 7, "7"), (2.0, 3.0, 9, "min")]


def test_chords_sticking_out_of_a_fix_are_trimmed_to_it() -> None:
    chart = apply_corrections(CHART, [_fix(0.5, 2.5, 5, "maj")])

    assert _spans(chart) == [(0.0, 0.5, 0, "maj"), (0.5, 2.5, 5, "maj"), (2.5, 3.0, 9, "min")]
    assert chart[0].id == CHART[0].id
    assert chart[0].confidence == 0.9


def test_a_fix_inside_one_chord_splits_it_into_two() -> None:
    chart = apply_corrections(CHART, [_fix(2.25, 2.5, 4, "min")])

    assert _spans(chart)[-3:] == [
        (2.0, 2.25, 9, "min"),
        (2.25, 2.5, 4, "min"),
        (2.5, 3.0, 9, "min"),
    ]
    assert len({event.id for event in chart}) == len(chart)


def test_a_fixed_passing_chord_stays_passing_but_a_fix_over_a_main_chord_does_not() -> None:
    passing = apply_corrections(CHART, [_fix(1.0, 1.25, 5, "maj")])
    main = apply_corrections(CHART, [_fix(1.0, 2.0, 5, "maj")])

    assert passing[1].is_passing
    assert not main[1].is_passing


def test_several_fixes_all_apply() -> None:
    chart = apply_corrections(CHART, [_fix(2.0, 3.0, 5, "maj"), _fix(0.0, 1.0, 2, "min")])

    assert _spans(chart)[0] == (0.0, 1.0, 2, "min")
    assert _spans(chart)[-1] == (2.0, 3.0, 5, "maj")
