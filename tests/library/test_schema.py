"""The library schema on a temporary database (tasks 4.1, 4.3 and 4.5; ADR-0049, ADR-0051,
ADR-0054)."""

from __future__ import annotations

import hashlib
import sqlite3
import struct
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from engine.library.repo import SCHEMA_VERSION, open_library

NOW = "2026-12-19T12:00:00+00:00"

SqlValue = str | int | float | bytes | None


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "library.sqlite3"


@pytest.fixture
def db(db_path: Path) -> Iterator[sqlite3.Connection]:
    connection = open_library(db_path)
    yield connection
    connection.close()


def _insert(db: sqlite3.Connection, table: str, **values: SqlValue) -> None:
    columns = ", ".join(values)
    placeholders = ", ".join("?" for _ in values)
    db.execute(f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", tuple(values.values()))


def _song(db: sqlite3.Connection, song_id: str = "s1", **overrides: SqlValue) -> None:
    values: dict[str, SqlValue] = {
        "id": song_id,
        "title": "Let It Be",
        "duration_seconds": 243.0,
        "created_at": NOW,
        "source": "file",
        "audio_path": None,
        "file_hash": hashlib.sha256(song_id.encode()).hexdigest(),
    }
    _insert(db, "songs", **(values | overrides))


def _analysis(db: sqlite3.Connection, **overrides: SqlValue) -> None:
    values: dict[str, SqlValue] = {
        "id": "a1",
        "song_id": "s1",
        "model_name": "btc",
        "created_at": NOW,
        "beat_times": struct.pack("<3d", 0.5, 1.0, 1.5),
    }
    _insert(db, "analyses", **(values | overrides))


def _chord_event(db: sqlite3.Connection, **overrides: SqlValue) -> None:
    values: dict[str, SqlValue] = {
        "id": "e1",
        "analysis_id": "a1",
        "start_time": 0.5,
        "end_time": 2.0,
        "root_pitch_class": 0,
        "quality": "maj",
        "bass_pitch_class": None,
        "is_passing": 0,
        "confidence": 0.9,
    }
    _insert(db, "chord_events", **(values | overrides))


def _alternative(db: sqlite3.Connection, **overrides: SqlValue) -> None:
    values: dict[str, SqlValue] = {
        "chord_event_id": "e1",
        "rank": 1,
        "root_pitch_class": 9,
        "quality": "min",
        "probability": 0.2,
    }
    _insert(db, "chord_alternatives", **(values | overrides))


def _correction(db: sqlite3.Connection, **overrides: SqlValue) -> None:
    values: dict[str, SqlValue] = {
        "id": "c1",
        "analysis_id": "a1",
        "start_time": 0.5,
        "end_time": 2.0,
        "original_root_pitch_class": 0,
        "original_quality": "maj",
        "original_bass_pitch_class": None,
        "corrected_root_pitch_class": 9,
        "corrected_quality": "min",
        "corrected_bass_pitch_class": None,
        "created_at": NOW,
        "note": None,
    }
    _insert(db, "corrections", **(values | overrides))


_INSERTS: dict[str, Callable[..., None]] = {
    "songs": _song,
    "analyses": _analysis,
    "chord_events": _chord_event,
    "chord_alternatives": _alternative,
    "corrections": _correction,
}


def _count(db: sqlite3.Connection, table: str) -> int:
    return int(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0])


def test_a_new_library_gets_every_table_and_the_schema_version(db: sqlite3.Connection) -> None:
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")}

    assert tables == {"songs", "analyses", "chord_events", "chord_alternatives", "corrections"}
    assert db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION


def test_reopening_a_library_keeps_its_rows(db_path: Path) -> None:
    first = open_library(db_path)
    _song(first)
    first.commit()
    first.close()

    second = open_library(db_path)
    try:
        assert _count(second, "songs") == 1
    finally:
        second.close()


def _make_v2_library(db_path: Path) -> None:
    """A library as schema v2 left it: v3 without chord_alternatives, holding one song."""
    connection = open_library(db_path)
    _song(connection)
    _analysis(connection)
    _chord_event(connection)
    connection.execute("DROP TABLE chord_alternatives")
    connection.execute("PRAGMA user_version = 2")
    connection.commit()
    connection.close()


def _schema(connection: sqlite3.Connection) -> set[tuple[str, str]]:
    rows = connection.execute("SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL")
    return {(name, " ".join(sql.split())) for name, sql in rows}


def test_a_v2_library_is_migrated_and_keeps_its_songs(db_path: Path, tmp_path: Path) -> None:
    _make_v2_library(db_path)

    migrated = open_library(db_path)
    fresh = open_library(tmp_path / "fresh.sqlite3")
    try:
        assert migrated.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert _count(migrated, "chord_events") == 1
        assert _count(migrated, "chord_alternatives") == 0
        assert _schema(migrated) == _schema(fresh)
    finally:
        migrated.close()
        fresh.close()


# Version 1 had no file hash and gets no migration: no real v1 library exists (ADR-0051).
@pytest.mark.parametrize("version", [1, SCHEMA_VERSION + 1])
def test_a_library_from_another_schema_version_is_refused(db_path: Path, version: int) -> None:
    other = sqlite3.connect(db_path)
    other.execute(f"PRAGMA user_version = {version}")
    other.close()

    with pytest.raises(RuntimeError, match=f"schema version {version}"):
        open_library(db_path)


def test_foreign_keys_are_enforced(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        _analysis(db, song_id="no-such-song")


def test_deleting_a_song_deletes_its_analyses_chords_and_corrections(
    db: sqlite3.Connection,
) -> None:
    _song(db)
    _analysis(db)
    _chord_event(db)
    _alternative(db)
    _correction(db)

    db.execute("DELETE FROM songs WHERE id = 's1'")

    for table in ("analyses", "chord_events", "chord_alternatives", "corrections"):
        assert _count(db, table) == 0, table


def test_only_mic_recordings_keep_an_audio_path(db: sqlite3.Connection) -> None:
    _song(db, "mic-song", source="mic", audio_path="audio/mic-song.wav")

    with pytest.raises(sqlite3.IntegrityError):
        _song(db, "mic-without-audio", source="mic", audio_path=None)
    with pytest.raises(sqlite3.IntegrityError):
        _song(db, "file-with-audio", source="file", audio_path="audio/x.mp3")


def test_two_songs_cannot_share_a_file_hash(db: sqlite3.Connection) -> None:
    _song(db, "s1", file_hash="a" * 64)

    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        _song(db, "s2", file_hash="a" * 64)


def test_correcting_the_same_span_twice_is_one_correction(db: sqlite3.Connection) -> None:
    _song(db)
    _analysis(db)
    _correction(db)

    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        _correction(db, id="c2", corrected_quality="min7")


@pytest.mark.parametrize(
    ("table", "bad"),
    [
        ("songs", {"title": ""}),
        ("songs", {"duration_seconds": -1.0}),
        ("songs", {"source": "radio"}),
        ("songs", {"file_hash": "abc"}),
        ("analyses", {"model_name": ""}),
        ("analyses", {"beat_times": b"\x00" * 7}),
        ("chord_events", {"root_pitch_class": 12}),
        ("chord_events", {"bass_pitch_class": -1}),
        ("chord_events", {"quality": "Maj7"}),
        ("chord_events", {"quality": ""}),
        ("chord_events", {"end_time": 0.5}),
        ("chord_events", {"is_passing": 2}),
        ("chord_events", {"confidence": 1.5}),
        ("chord_events", {"root_pitch_class": "C"}),
        ("chord_alternatives", {"rank": 4}),
        ("chord_alternatives", {"probability": 1.5}),
        ("chord_alternatives", {"quality": "Min"}),
        ("chord_alternatives", {"chord_event_id": "no-such-chord"}),
        ("corrections", {"end_time": 0.25}),
        ("corrections", {"corrected_root_pitch_class": 12}),
        ("corrections", {"original_quality": "MIN"}),
    ],
)
def test_invalid_rows_are_rejected(
    db: sqlite3.Connection, table: str, bad: dict[str, SqlValue]
) -> None:
    if table != "songs":
        _song(db)
        if table != "analyses":
            _analysis(db)
            if table == "chord_alternatives":
                _chord_event(db)

    with pytest.raises(sqlite3.IntegrityError):
        _INSERTS[table](db, **bad)
