"""The repository layer on a temporary library folder (task 4.2, ADR-0050)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from engine.analysis.sections import find_sections
from engine.analysis.vocab import simplify
from engine.core.types import Analysis, ChordEvent, Song
from engine.library.repo import Library, Source, open_library

BEAT = 0.5
# C G Am F, two seconds each, six times over: repeats long enough to become sections.
PROGRESSION = [(0, "maj"), (7, "maj"), (9, "min"), (5, "maj")]
BEATS = tuple(i * BEAT for i in range(97))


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
            )
        )
    return tuple(events)


def _song_and_analysis(title: str = "Let It Be", minute: int = 0) -> tuple[Song, Analysis]:
    created = datetime(2026, 12, 20, 12, minute, tzinfo=UTC)
    song = Song(title=title, duration_seconds=48.0, created_at=created)
    events = _events()
    simple = simplify(events)
    analysis = Analysis(
        song_id=song.id,
        model_name="btc",
        chord_events=events,
        simple_chord_events=simple,
        sections=find_sections(simple, BEATS),
        created_at=created,
    )
    return song, analysis


@pytest.fixture
def library(tmp_path: Path) -> Library:
    return Library(tmp_path / "library")


def test_a_saved_song_loads_back_as_it_was_saved(library: Library) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS)

    saved, loaded = library.load_song(song.id)

    assert saved.song == song
    assert saved.source == "file"
    assert saved.audio_file is None
    assert loaded == analysis
    assert len(loaded.sections) > 1
    assert loaded.simple_chord_events != loaded.chord_events


def test_only_the_detailed_chords_and_beats_are_stored(library: Library, tmp_path: Path) -> None:
    song, analysis = _song_and_analysis()
    library.save_song(song, "file", analysis, BEATS)

    connection = open_library(tmp_path / "library" / "library.sqlite3")
    try:
        stored = connection.execute("SELECT count(*) FROM chord_events").fetchone()[0]
    finally:
        connection.close()

    assert stored == len(analysis.chord_events)


def test_a_mic_recording_keeps_its_audio_file(library: Library, tmp_path: Path) -> None:
    song, analysis = _song_and_analysis()

    saved = library.save_song(song, "mic", analysis, BEATS, audio=b"RIFF-audio", suffix=".wav")

    assert saved.audio_file == tmp_path / "library" / "audio" / f"{song.id}.wav"
    assert saved.audio_file.read_bytes() == b"RIFF-audio"
    assert library.load_song(song.id)[0].audio_file == saved.audio_file


@pytest.mark.parametrize(
    ("source", "audio"),
    [("mic", None), ("file", b"RIFF-audio")],
)
def test_only_a_mic_recording_may_pass_audio(
    library: Library, source: Source, audio: bytes | None
) -> None:
    song, analysis = _song_and_analysis()

    with pytest.raises(ValueError, match="mic recording"):
        library.save_song(song, source, analysis, BEATS, audio=audio, suffix=".wav")

    assert library.list_songs() == ()


def test_an_analysis_for_another_song_is_refused(library: Library) -> None:
    song, _ = _song_and_analysis()
    _, other_analysis = _song_and_analysis()

    with pytest.raises(ValueError, match="analysis is for song"):
        library.save_song(song, "file", other_analysis, BEATS)


def test_a_failed_save_leaves_no_audio_file_and_no_song(library: Library, tmp_path: Path) -> None:
    first, analysis = _song_and_analysis()
    library.save_song(first, "file", analysis, BEATS)
    # The second song reuses the first analysis's id, so its insert fails after the
    # audio file is written.
    second = Song(title="Help!", duration_seconds=48.0, created_at=first.created_at)
    clashing = analysis.model_copy(update={"song_id": second.id})

    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        library.save_song(second, "mic", clashing, BEATS, audio=b"RIFF-audio", suffix=".wav")

    assert not (tmp_path / "library" / "audio" / f"{second.id}.wav").exists()
    assert [saved.song.id for saved in library.list_songs()] == [first.id]


def test_saving_a_song_id_twice_keeps_the_first_songs_audio(library: Library) -> None:
    song, analysis = _song_and_analysis()
    saved = library.save_song(song, "mic", analysis, BEATS, audio=b"first", suffix=".wav")
    again = analysis.model_copy(update={"id": "another-analysis"})

    with pytest.raises(FileExistsError):
        library.save_song(song, "mic", again, BEATS, audio=b"second", suffix=".wav")

    assert saved.audio_file is not None
    assert saved.audio_file.read_bytes() == b"first"


def test_songs_are_listed_newest_first(library: Library) -> None:
    older, older_analysis = _song_and_analysis("Yesterday", minute=1)
    newer, newer_analysis = _song_and_analysis("Something", minute=2)
    library.save_song(older, "file", older_analysis, BEATS)
    library.save_song(newer, "mic", newer_analysis, BEATS, audio=b"x", suffix=".wav")

    listed = library.list_songs()

    assert [saved.song for saved in listed] == [newer, older]
    assert [saved.source for saved in listed] == ["mic", "file"]


def test_deleting_a_song_removes_its_rows_and_audio_file(library: Library) -> None:
    song, analysis = _song_and_analysis()
    saved = library.save_song(song, "mic", analysis, BEATS, audio=b"x", suffix=".wav")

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
