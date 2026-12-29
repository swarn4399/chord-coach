"""The repository layer on a temporary library folder (tasks 4.2, 4.3, 4.4b and 4.5;
ADR-0050, ADR-0051, ADR-0053, ADR-0054)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from engine.analysis.sections import find_sections
from engine.analysis.vocab import simplify
from engine.core.types import Analysis, ChordAlternative, ChordEvent, Key, KeyStretch, Song
from engine.library import repo
from engine.library.repo import Library, Source, TitleTakenError, open_library
from engine.theory.explanations import explained_patterns
from engine.theory.key import detect_keys
from engine.theory.numerals import key_stretch, label_chords

BEAT = 0.5
# C G Am F, two seconds each, six times over: repeats long enough to become sections.
PROGRESSION = [(0, "maj"), (7, "maj"), (9, "min"), (5, "maj")]
BEATS = tuple(i * BEAT for i in range(97))
UPLOAD = b"ID3-uploaded-file"


def _events() -> tuple[ChordEvent, ...]:
    events: list[ChordEvent] = []
    for i in range(24):
        root, quality = PROGRESSION[i % 4]
        start = i * 2.0
        if i == 5:
            # A 7th flicker and a passing chord, so the Simple view differs from Detailed.
            events.append(
                ChordEvent(
                    start_time=start, end_time=start + 1.0, root_pitch_class=root, quality="7"
                )
            )
            events.append(
                ChordEvent(
                    start_time=start + 1.0,
                    end_time=start + 1.25,
                    root_pitch_class=2,
                    quality="min",
                    is_passing=True,
                )
            )
            events.append(
                ChordEvent(
                    start_time=start + 1.25,
                    end_time=start + 2.0,
                    root_pitch_class=root,
                    quality=quality,
                    bass_pitch_class=11,
                    confidence=0.4,
                )
            )
            continue
        events.append(
            ChordEvent(
                start_time=start,
                end_time=start + 2.0,
                root_pitch_class=root,
                quality=quality,
                confidence=0.9,
                alternatives=(
                    ChordAlternative(
                        root_pitch_class=(root + 4) % 12, quality="min", probability=0.3
                    ),
                    ChordAlternative(root_pitch_class=root, quality="7", probability=0.1),
                ),
            )
        )
    return tuple(events)


def _song_and_analysis(title: str = "Let It Be", minute: int = 0) -> tuple[Song, Analysis]:
    created = datetime(2026, 12, 20, 12, minute, tzinfo=UTC)
    song = Song(title=title, duration_seconds=48.0, created_at=created)
    events = _events()
    simple = simplify(events)
    keys = detect_keys(events)
    analysis = Analysis(
        song_id=song.id,
        model_name="btc",
        chord_events=events,
        simple_chord_events=simple,
        sections=find_sections(simple, BEATS),
        keys=keys,
        chord_labels=label_chords(events, keys),
        simple_chord_labels=label_chords(simple, keys),
        patterns=explained_patterns(simple, keys),
        created_at=created,
    )
    return song, analysis


@pytest.fixture
def library(tmp_path: Path) -> Library:
    return Library(tmp_path / "library")


def test_a_saved_song_loads_back_as_it_was_saved(library: Library) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)

    saved, loaded, corrections = library.load_song(song.id)

    assert saved.song == song
    assert saved.source == "file"
    assert saved.audio_file is None
    assert loaded == analysis
    assert len(loaded.sections) > 1
    assert loaded.simple_chord_events != loaded.chord_events
    assert loaded.chord_events[0].alternatives
    assert corrections == ()


def test_only_the_detailed_chords_and_beats_are_stored(library: Library, tmp_path: Path) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)

    connection = open_library(tmp_path / "library" / "library.sqlite3")
    try:
        stored = connection.execute("SELECT count(*) FROM chord_events").fetchone()[0]
    finally:
        connection.close()

    assert stored == len(analysis.chord_events)


def test_a_mic_recording_keeps_its_audio_file(library: Library, tmp_path: Path) -> None:
    song, analysis = _song_and_analysis()

    saved = library.save_song(song, "mic", analysis, BEATS, b"RIFF-audio", suffix=".wav")

    assert saved.audio_file == tmp_path / "library" / "audio" / f"{song.id}.wav"
    assert saved.audio_file.read_bytes() == b"RIFF-audio"
    assert library.load_song(song.id)[0].audio_file == saved.audio_file


def test_an_uploaded_file_keeps_no_audio(library: Library, tmp_path: Path) -> None:
    song, analysis = _song_and_analysis()

    saved = library.save_song(song, "file", analysis, BEATS, UPLOAD, suffix=".mp3")

    assert saved.audio_file is None
    assert not (tmp_path / "library" / "audio").exists()


def test_an_analysis_for_another_song_is_refused(library: Library) -> None:
    song, _ = _song_and_analysis()
    _, other_analysis = _song_and_analysis()

    with pytest.raises(ValueError, match="analysis is for song"):
        library.save_song(song, "file", other_analysis, BEATS, UPLOAD)


def test_a_failed_save_leaves_no_audio_file_and_no_song(library: Library, tmp_path: Path) -> None:
    first, analysis = _song_and_analysis()
    library.save_song(first, "file", analysis, BEATS, UPLOAD)
    # The second song reuses the first analysis's id, so its insert fails after the
    # audio file is written.
    second = Song(title="Help!", duration_seconds=48.0, created_at=first.created_at)
    clashing = analysis.model_copy(update={"song_id": second.id})

    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        library.save_song(second, "mic", clashing, BEATS, b"RIFF-audio", suffix=".wav")

    assert not (tmp_path / "library" / "audio" / f"{second.id}.wav").exists()
    assert [saved.song.id for saved in library.list_songs()] == [first.id]


def test_saving_a_song_id_twice_keeps_the_first_songs_audio(library: Library) -> None:
    song, analysis = _song_and_analysis()
    saved = library.save_song(song, "mic", analysis, BEATS, b"first", suffix=".wav")
    again = analysis.model_copy(update={"id": "another-analysis"})

    with pytest.raises(FileExistsError):
        library.save_song(song, "mic", again, BEATS, b"second", suffix=".wav")

    assert saved.audio_file is not None
    assert saved.audio_file.read_bytes() == b"first"


def test_songs_are_listed_newest_first(library: Library) -> None:
    older, older_analysis = _song_and_analysis("Yesterday", minute=1)
    newer, newer_analysis = _song_and_analysis("Something", minute=2)
    library.save_song(older, "file", older_analysis, BEATS, UPLOAD)
    library.save_song(newer, "mic", newer_analysis, BEATS, b"x", suffix=".wav")

    listed = library.list_songs()

    assert [saved.song for saved in listed] == [newer, older]
    assert [saved.source for saved in listed] == ["mic", "file"]


def test_deleting_a_song_removes_its_rows_and_audio_file(library: Library) -> None:
    song, analysis = _song_and_analysis()
    saved = library.save_song(song, "mic", analysis, BEATS, b"x", suffix=".wav")

    library.delete_song(song.id)

    assert library.list_songs() == ()
    assert saved.audio_file is not None
    assert not saved.audio_file.exists()
    with pytest.raises(KeyError):
        library.load_song(song.id)


def test_an_unknown_song_id_is_a_key_error(library: Library) -> None:
    with pytest.raises(KeyError):
        library.load_song("no-such-song")
    with pytest.raises(KeyError):
        library.delete_song("no-such-song")


@pytest.mark.parametrize("source", ["file", "mic"])
def test_the_same_bytes_find_the_saved_song(library: Library, source: Source) -> None:
    song, analysis = _song_and_analysis()
    saved = library.save_song(song, source, analysis, BEATS, UPLOAD, suffix=".wav")

    assert library.find_song(UPLOAD) == saved


def test_different_bytes_find_nothing(library: Library) -> None:
    assert library.find_song(UPLOAD) is None
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)

    assert library.find_song(UPLOAD + b"!") is None


def test_saving_the_same_bytes_twice_is_refused(library: Library) -> None:
    first, first_analysis = _song_and_analysis("Let It Be")
    second, second_analysis = _song_and_analysis("Let It Be (again)")
    library.save_song(first, "file", first_analysis, BEATS, UPLOAD)

    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        library.save_song(second, "file", second_analysis, BEATS, UPLOAD)

    assert [saved.song.id for saved in library.list_songs()] == [first.id]


def _saved_titled(library: Library, title: str, audio: bytes) -> Song:
    song, analysis = _song_and_analysis(title)
    return library.save_song(song, "file", analysis, BEATS, audio).song


def test_a_renamed_song_keeps_its_title_after_reopening(library: Library, tmp_path: Path) -> None:
    song = _saved_titled(library, "Recording 20 Dec 2026, 14:05", UPLOAD)

    renamed = library.rename_song(song.id, "  Let It Be, live  ")

    assert renamed.song == song.model_copy(update={"title": "Let It Be, live"})
    reopened = Library(tmp_path / "library")
    assert reopened.load_song(song.id)[0].song.title == "Let It Be, live"
    assert [saved.song.title for saved in reopened.list_songs()] == ["Let It Be, live"]


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_an_empty_or_too_long_title_is_refused(library: Library, title: str) -> None:
    song = _saved_titled(library, "Help!", UPLOAD)

    with pytest.raises(ValueError, match="title"):
        library.rename_song(song.id, title)

    assert library.load_song(song.id)[0].song.title == "Help!"


def test_a_title_of_200_characters_is_allowed(library: Library) -> None:
    song = _saved_titled(library, "Help!", UPLOAD)

    assert library.rename_song(song.id, "x" * 200).song.title == "x" * 200


def test_another_songs_title_is_refused_whatever_its_case(library: Library) -> None:
    _saved_titled(library, "Let It Be", UPLOAD)
    song = _saved_titled(library, "Help!", b"other audio")

    with pytest.raises(TitleTakenError, match="A song called 'let it be' already exists"):
        library.rename_song(song.id, "let it be")

    assert library.load_song(song.id)[0].song.title == "Help!"


def test_a_song_can_change_the_case_of_its_own_title(library: Library) -> None:
    song = _saved_titled(library, "let it be", UPLOAD)

    assert library.rename_song(song.id, "Let It Be").song.title == "Let It Be"


def test_renaming_an_unknown_song_is_a_key_error(library: Library) -> None:
    with pytest.raises(KeyError):
        library.rename_song("no-such-song", "Help!")


def test_a_saved_song_with_a_taken_title_is_numbered(library: Library) -> None:
    first = _saved_titled(library, "Recording 20 Dec 2026, 14:05", b"one")
    second = _saved_titled(library, "recording 20 dec 2026, 14:05", b"two")
    third = _saved_titled(library, "Recording 20 Dec 2026, 14:05", b"three")

    assert first.title == "Recording 20 Dec 2026, 14:05"
    assert second.title == "recording 20 dec 2026, 14:05 (2)"
    assert third.title == "Recording 20 Dec 2026, 14:05 (3)"
    assert {saved.song.title for saved in library.list_songs()} == {
        first.title,
        second.title,
        third.title,
    }


# Task 4.5's gate: a fix persists, and the chart is reopened with it (ADR-0054).
def test_a_fix_is_kept_after_reopening_and_shows_in_both_views(
    library: Library, tmp_path: Path
) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)
    # 2.0-4.0 is the model's G; the user says it's Em7.
    fix = library.add_correction(song.id, 2.0, 4.0, 4, "min7")

    _, loaded, corrections = Library(tmp_path / "library").load_song(song.id)

    assert corrections == (fix,)
    assert (fix.original.root_pitch_class, fix.original.quality) == (7, "maj")
    detailed = loaded.chord_events[1]
    assert (detailed.start_time, detailed.end_time, detailed.root_pitch_class) == (2.0, 4.0, 4)
    assert detailed.id == fix.id
    simple = loaded.simple_chord_events[1]
    assert (simple.root_pitch_class, simple.quality) == (4, "min7")


def test_the_keys_and_labels_are_worked_out_from_the_fixed_chords(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)
    library.add_correction(song.id, 2.0, 4.0, 4, "min7")
    keys = (key_stretch(0.0, 4.0, Key(tonic_pitch_class=4, mode="minor")),)
    seen: list[tuple[ChordEvent, ...]] = []

    def detect_keys(events: tuple[ChordEvent, ...]) -> tuple[KeyStretch, ...]:
        seen.append(events)
        return keys

    monkeypatch.setattr(repo, "detect_keys", detect_keys)
    _, loaded, _ = library.load_song(song.id)

    assert loaded.keys == keys
    assert seen == [loaded.chord_events]
    assert loaded.chord_labels == label_chords(loaded.chord_events, keys)
    assert loaded.simple_chord_labels == label_chords(loaded.simple_chord_events, keys)


def test_the_patterns_follow_a_fix(library: Library) -> None:
    created = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
    song = Song(title="Two five one", duration_seconds=8.0, created_at=created)
    events = tuple(
        ChordEvent(start_time=start, end_time=start + 2, root_pitch_class=root, quality=quality)
        for start, root, quality in (
            (0.0, 0, "maj"),
            (2.0, 2, "min"),
            (4.0, 7, "maj"),
            (6.0, 0, "maj"),
        )
    )
    _, analysis = _song_and_analysis()
    chart = analysis.model_copy(update={"song_id": song.id, "chord_events": events})
    library.save_song(song, "file", chart, BEATS, UPLOAD)

    before = library.load_song(song.id)[1].patterns
    library.add_correction(song.id, 2.0, 4.0, 5, "maj")
    after = library.load_song(song.id)[1].patterns

    assert [(p.name, p.start_time, p.end_time) for p in before] == [("ii-V-I", 2.0, 8.0)]
    assert [(p.name, p.start_time, p.end_time) for p in after] == [("IV-V-I", 2.0, 8.0)]


def test_a_fix_over_a_simple_chord_replaces_the_chords_under_it(library: Library) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)

    # 10.0-12.0 is G7 | passing Dm | G/B in Detailed, one G in Simple.
    fix = library.add_correction(song.id, 10.0, 12.0, 9, "min")
    _, loaded, _ = library.load_song(song.id)

    under = [e for e in loaded.chord_events if 10.0 <= e.start_time < 12.0]
    assert [(e.root_pitch_class, e.quality) for e in under] == [(9, "min")]
    assert (fix.original.root_pitch_class, fix.original.quality) == (7, "7")


def test_a_new_fix_replaces_every_fix_it_overlaps(library: Library) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)
    library.add_correction(song.id, 10.0, 11.0, 9, "min")
    library.add_correction(song.id, 11.25, 12.0, 4, "maj")
    kept = library.add_correction(song.id, 0.0, 2.0, 2, "maj")

    newest = library.add_correction(song.id, 10.0, 12.0, 9, "7")

    assert library.load_song(song.id)[2] == (kept, newest)


def test_undoing_a_fix_brings_the_models_chord_back(library: Library) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)
    fix = library.add_correction(song.id, 2.0, 4.0, 4, "min7")

    library.remove_correction(song.id, fix.id)

    _, loaded, corrections = library.load_song(song.id)
    assert loaded == analysis
    assert corrections == ()


def test_undoing_an_unknown_fix_or_another_songs_fix_is_a_key_error(library: Library) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)
    other, other_analysis = _song_and_analysis("Help!")
    library.save_song(other, "file", other_analysis, BEATS, b"other-upload")
    fix = library.add_correction(song.id, 2.0, 4.0, 4, "min7")

    with pytest.raises(KeyError):
        library.remove_correction(song.id, "no-such-fix")
    with pytest.raises(KeyError):
        library.remove_correction(other.id, fix.id)


@pytest.mark.parametrize(
    ("start", "end", "root", "quality"),
    [
        (2.0, 4.0, 4, "min77"),  # not a quality
        (2.0, 4.0, 12, "min"),  # not a pitch class
        (4.0, 2.0, 4, "min"),  # ends before it starts
        (60.0, 62.0, 4, "min"),  # past the last chord
    ],
)
def test_an_impossible_fix_is_refused(
    library: Library, start: float, end: float, root: int, quality: str
) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)

    with pytest.raises(ValueError):
        library.add_correction(song.id, start, end, root, quality)
    assert library.load_song(song.id)[2] == ()


def test_fixing_an_unknown_song_is_a_key_error(library: Library) -> None:
    with pytest.raises(KeyError):
        library.add_correction("no-such-song", 2.0, 4.0, 4, "min")


# Task 4.6: the fix report reads the model's own chart and the fixes (ADR-0055).
def test_song_fixes_gives_the_models_chart_and_the_fixes_for_every_song(library: Library) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS, UPLOAD)
    unfixed, unfixed_analysis = _song_and_analysis("Help!", minute=1)
    library.save_song(unfixed, "file", unfixed_analysis, BEATS, b"other-upload")
    fix = library.add_correction(song.id, 2.0, 4.0, 4, "min7")

    newest, oldest = library.song_fixes()

    assert (newest.song, newest.model_chart, newest.corrections) == (
        unfixed,
        unfixed_analysis.chord_events,
        (),
    )
    assert (oldest.song, oldest.model_chart, oldest.corrections) == (
        song,
        analysis.chord_events,
        (fix,),
    )
