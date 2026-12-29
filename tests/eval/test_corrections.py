"""`make eval-corrections`: the fix report (task 4.6, ADR-0055)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from engine.analysis.sections import find_sections
from engine.analysis.vocab import simplify
from engine.core.types import Analysis, ChordAlternative, ChordEvent, Correction, Song
from engine.library.repo import Library, SongFixes
from eval.corrections import HEADING, Fix, kind, report, suggestion_rank

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)


def _alt(root: int, quality: str) -> ChordAlternative:
    return ChordAlternative(root_pitch_class=root, quality=quality, probability=0.1)


# C | G | Am | F, two seconds each. F was saved without suggestions.
CHART = (
    ChordEvent(
        start_time=0.0,
        end_time=2.0,
        root_pitch_class=0,
        quality="maj",
        alternatives=(_alt(9, "min"), _alt(0, "maj7")),
    ),
    ChordEvent(
        start_time=2.0,
        end_time=4.0,
        root_pitch_class=7,
        quality="maj",
        alternatives=(_alt(4, "min"), _alt(7, "9")),
    ),
    ChordEvent(
        start_time=4.0,
        end_time=6.0,
        root_pitch_class=9,
        quality="min",
        alternatives=(_alt(0, "maj"),),
    ),
    ChordEvent(start_time=6.0, end_time=8.0, root_pitch_class=5, quality="maj"),
)


def _correction(model: ChordEvent, root: int, quality: str) -> Correction:
    original = model.model_copy(update={"alternatives": ()})
    return Correction(
        analysis_id="a1",
        original=original,
        corrected=original.model_copy(update={"root_pitch_class": root, "quality": quality}),
        created_at=NOW,
    )


def _fix(index: int, root: int, quality: str) -> Fix:
    return Fix(_correction(CHART[index], root, quality), CHART[index])


def test_a_fix_changes_the_quality_the_root_both_or_nothing() -> None:
    assert kind(_fix(1, 7, "7").correction) == "quality only"
    assert kind(_fix(1, 4, "maj").correction) == "root only"
    assert kind(_fix(0, 9, "min").correction) == "both"
    assert kind(_fix(3, 5, "maj").correction) == "no change"


def test_the_suggestion_a_fix_took_is_found_directly_or_in_its_simple_form() -> None:
    assert suggestion_rank(_fix(0, 9, "min")) == "#1"
    assert suggestion_rank(_fix(0, 0, "maj7")) == "#2"
    assert suggestion_rank(_fix(1, 7, "7")) == "#2"  # G9, offered as G7 in the Simple view
    assert suggestion_rank(_fix(2, 9, "maj")) == "Other..."
    assert suggestion_rank(_fix(3, 2, "min")) is None  # saved without suggestions


def test_no_fixes_says_so() -> None:
    song = SongFixes(song=_song("Let It Be"), model_chart=CHART, corrections=())

    assert report([song]) == "No fixes yet: fix chords on the page and run this again."


def test_the_report_counts_fixes_kinds_swaps_and_suggestions() -> None:
    fixed = SongFixes(
        song=_song("Let It Be"),
        model_chart=CHART,
        corrections=(
            _correction(CHART[0], 9, "min"),
            _correction(CHART[1], 7, "7"),
            _correction(CHART[2], 9, "maj"),
            _correction(CHART[3], 5, "min"),
        ),
    )
    unfixed = SongFixes(song=_song("Help!"), model_chart=CHART, corrections=())

    text = report([fixed, unfixed])

    assert text.startswith(HEADING)
    assert "4 fixes in 1 of 2 songs, covering 50.0% of the chords' playing time." in text
    assert "quality only    3   75%" in text
    assert "both            1   25%" in text
    assert "C -> Am    1" in text
    assert "maj -> 7      1" in text
    assert "(3 of 4 fixes had suggestions)" in text
    assert "#1          1   33%" in text
    assert "Other...    1   33%" in text


# Task 4.6's gate: fixes saved in a library are reported the same once it is reopened.
def test_fixes_saved_in_a_library_are_reported_after_reopening_it(tmp_path: Path) -> None:
    song = _song("Let It Be")
    simple = simplify(CHART)
    analysis = Analysis(
        song_id=song.id,
        model_name="btc",
        chord_events=CHART,
        simple_chord_events=simple,
        sections=find_sections(simple, ()),
        keys=(),
        chord_labels=(),
        simple_chord_labels=(),
        patterns=(),
        created_at=NOW,
    )
    library = Library(tmp_path / "library")
    library.save_song(song, "file", analysis, (), b"let-it-be")
    library.add_correction(song.id, 0.0, 2.0, 9, "min")
    library.add_correction(song.id, 2.0, 4.0, 7, "7")
    before = report(library.song_fixes())

    after = report(Library(tmp_path / "library").song_fixes())

    assert after == before
    assert "2 fixes in 1 of 1 songs" in after
    assert "#1          1   50%" in after
    assert "#2          1   50%" in after


def _song(title: str) -> Song:
    return Song(title=title, duration_seconds=8.0, created_at=NOW)
