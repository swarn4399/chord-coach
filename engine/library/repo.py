"""The song library: the only module that opens a DB connection.

A `Library` is one folder holding `library.sqlite3` and `audio/`, where mic recordings
keep their audio (ADR-0049). It stores a song with its one analysis: the Detailed chords
and the beats. The Simple view and the sections are recomputed on load (ADR-0050). Each
song keeps a hash of its audio bytes, so a file uploaded again is found (ADR-0051). No
two songs share a title, ignoring case: a rename to a taken title is refused, and a
song saved with one is numbered (ADR-0053).
`open_library` applies `schema.sql` to a new database and refuses one written by a
different schema version; there are no migrations yet (ADR-0015).
"""

from __future__ import annotations

import hashlib
import sqlite3
import struct
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Final, Literal

from engine.analysis.sections import find_sections
from engine.analysis.vocab import simplify
from engine.core.types import Analysis, ChordEvent, Song

# Must equal the `PRAGMA user_version` at the end of schema.sql.
SCHEMA_VERSION: Final[int] = 2

MAX_TITLE_LENGTH: Final[int] = 200

_SCHEMA_FILE: Final = Path(__file__).with_name("schema.sql")
_DB_NAME: Final = "library.sqlite3"
_AUDIO_DIR: Final = "audio"
_SONG_COLUMNS: Final = "id, title, duration_seconds, created_at, source, audio_path"
_EVENT_COLUMNS: Final = (
    "id, start_time, end_time, root_pitch_class, quality, bass_pitch_class, is_passing, confidence"
)

Source = Literal["file", "mic"]


class TitleTakenError(ValueError):
    """Another song already has this title, ignoring case."""


@dataclass(frozen=True)
class SavedSong:
    """A song in the library: where it came from, and its audio file if it keeps one."""

    song: Song
    source: Source
    audio_file: Path | None


class Library:
    """The song library in `folder`. Each method opens its own connection, so a Library
    can be shared between threads."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def save_song(
        self,
        song: Song,
        source: Source,
        analysis: Analysis,
        beat_times: Sequence[float],
        audio: bytes,
        suffix: str = "",
    ) -> SavedSong:
        """Store a song with its analysis and the beats it was segmented on.

        Every song's audio is hashed. A mic recording also keeps its audio, in a file
        with `suffix` as its extension (".wav"); an uploaded file stays on the user's
        device. Saving audio that is already in the library is refused by the database.
        A title another song has is numbered: "Help! (2)", "Help! (3)", ...
        """
        if analysis.song_id != song.id:
            raise ValueError(f"analysis is for song {analysis.song_id}, not {song.id}")
        audio_path = None
        if source == "mic":
            audio_path = f"{_AUDIO_DIR}/{song.id}{suffix}"
            self._write_new_file(audio_path, audio)
        try:
            with self._connect() as connection:
                title = _free_title(_titles(connection), song.title)
                song = song.model_copy(update={"title": title})
                _insert_song(connection, song, source, audio_path, _file_hash(audio))
                _insert_analysis(connection, analysis, beat_times)
        except BaseException:
            if audio_path is not None:
                (self._folder / audio_path).unlink()
            raise
        return self._saved(song, source, audio_path)

    def list_songs(self) -> tuple[SavedSong, ...]:
        """Every saved song, newest first."""
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {_SONG_COLUMNS} FROM songs ORDER BY created_at DESC, id"
            ).fetchall()
        return tuple(self._saved_from_row(row) for row in rows)

    def rename_song(self, song_id: str, title: str) -> SavedSong:
        """Give a song a new title, trimmed; raises ValueError if it is empty or longer than
        MAX_TITLE_LENGTH, and TitleTakenError if another song has it, ignoring case."""
        title = title.strip()
        if not 0 < len(title) <= MAX_TITLE_LENGTH:
            raise ValueError(f"a title must be 1 to {MAX_TITLE_LENGTH} characters")
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_SONG_COLUMNS} FROM songs WHERE id = ?", (song_id,)
            ).fetchone()
            if row is None:
                raise KeyError(song_id)
            if title.casefold() in _titles(connection, except_id=song_id):
                raise TitleTakenError(f"A song called '{title}' already exists")
            connection.execute("UPDATE songs SET title = ? WHERE id = ?", (title, song_id))
        saved = self._saved_from_row(row)
        return replace(saved, song=saved.song.model_copy(update={"title": title}))

    def find_song(self, audio: bytes) -> SavedSong | None:
        """The saved song with exactly these audio bytes, if there is one."""
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_SONG_COLUMNS} FROM songs WHERE file_hash = ?", (_file_hash(audio),)
            ).fetchone()
        return None if row is None else self._saved_from_row(row)

    def load_song(self, song_id: str) -> tuple[SavedSong, Analysis]:
        """A saved song and its analysis, with the Simple view and sections recomputed."""
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_SONG_COLUMNS} FROM songs WHERE id = ?", (song_id,)
            ).fetchone()
            if row is None:
                raise KeyError(song_id)
            analysis = _load_analysis(connection, song_id)
        return self._saved_from_row(row), analysis

    def delete_song(self, song_id: str) -> None:
        """Remove a song, its analysis and corrections, and its audio file."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT audio_path FROM songs WHERE id = ?", (song_id,)
            ).fetchone()
            if row is None:
                raise KeyError(song_id)
            connection.execute("DELETE FROM songs WHERE id = ?", (song_id,))
        if row[0] is not None:
            (self._folder / row[0]).unlink(missing_ok=True)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """A connection whose work commits as one transaction, or rolls back on error."""
        connection = open_library(self._folder / _DB_NAME)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _write_new_file(self, audio_path: str, audio: bytes) -> None:
        path = self._folder / audio_path
        path.parent.mkdir(exist_ok=True)
        # "x" refuses to overwrite: a clashing song id must not cost an existing song
        # its audio when the failed insert cleans up.
        with path.open("xb") as out:
            out.write(audio)

    def _saved(self, song: Song, source: Source, audio_path: str | None) -> SavedSong:
        audio_file = self._folder / audio_path if audio_path is not None else None
        return SavedSong(song, source, audio_file)

    def _saved_from_row(self, row: tuple[Any, ...]) -> SavedSong:
        song_id, title, duration_seconds, created_at, source, audio_path = row
        song = Song(
            id=song_id,
            title=title,
            duration_seconds=duration_seconds,
            created_at=datetime.fromisoformat(created_at),
        )
        return self._saved(song, source, audio_path)


def open_library(path: Path) -> sqlite3.Connection:
    """Open the library database at `path`, creating its tables if it is new.

    Foreign keys are switched on for the connection, since SQLite leaves them off and
    the schema relies on them to delete a song's analyses, chords and corrections.
    Raises RuntimeError if the database was written by another schema version.
    """
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        version = _user_version(connection)
        if version == 0:
            # executescript commits any open transaction first; wrapping the script in
            # its own BEGIN/COMMIT means a failure leaves the database empty.
            connection.executescript(f"BEGIN;\n{_SCHEMA_FILE.read_text(encoding='utf-8')}\nCOMMIT;")
            version = _user_version(connection)
        if version != SCHEMA_VERSION:
            raise RuntimeError(
                f"library at {path} is schema version {version}, this code expects {SCHEMA_VERSION}"
            )
    except BaseException:
        connection.close()
        raise
    return connection


def _user_version(connection: sqlite3.Connection) -> int:
    row = connection.execute("PRAGMA user_version").fetchone()
    return int(row[0])


def _titles(connection: sqlite3.Connection, except_id: str = "") -> set[str]:
    """Every song's title but `except_id`'s, casefolded for comparing."""
    rows = connection.execute("SELECT title FROM songs WHERE id != ?", (except_id,))
    return {title.casefold() for (title,) in rows}


def _free_title(taken: set[str], title: str) -> str:
    """`title`, or the first of "title (2)", "title (3)", ... that isn't taken."""
    candidate, number = title, 1
    while candidate.casefold() in taken:
        number += 1
        candidate = f"{title} ({number})"
    return candidate


def _file_hash(audio: bytes) -> str:
    return hashlib.sha256(audio).hexdigest()


def _insert_song(
    connection: sqlite3.Connection,
    song: Song,
    source: Source,
    audio_path: str | None,
    file_hash: str,
) -> None:
    connection.execute(
        f"INSERT INTO songs ({_SONG_COLUMNS}, file_hash) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            song.id,
            song.title,
            song.duration_seconds,
            song.created_at.isoformat(),
            source,
            audio_path,
            file_hash,
        ),
    )


def _insert_analysis(
    connection: sqlite3.Connection, analysis: Analysis, beat_times: Sequence[float]
) -> None:
    connection.execute(
        "INSERT INTO analyses (id, song_id, model_name, created_at, beat_times)"
        " VALUES (?, ?, ?, ?, ?)",
        (
            analysis.id,
            analysis.song_id,
            analysis.model_name,
            analysis.created_at.isoformat(),
            struct.pack(f"<{len(beat_times)}d", *beat_times),
        ),
    )
    connection.executemany(
        f"INSERT INTO chord_events (analysis_id, {_EVENT_COLUMNS})"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                analysis.id,
                e.id,
                e.start_time,
                e.end_time,
                e.root_pitch_class,
                e.quality,
                e.bass_pitch_class,
                int(e.is_passing),
                e.confidence,
            )
            for e in analysis.chord_events
        ],
    )


def _load_analysis(connection: sqlite3.Connection, song_id: str) -> Analysis:
    analysis_id, model_name, created_at, beat_blob = connection.execute(
        "SELECT id, model_name, created_at, beat_times FROM analyses WHERE song_id = ?",
        (song_id,),
    ).fetchone()
    rows = connection.execute(
        f"SELECT {_EVENT_COLUMNS} FROM chord_events WHERE analysis_id = ? ORDER BY start_time",
        (analysis_id,),
    ).fetchall()
    events = tuple(
        ChordEvent(
            id=row[0],
            start_time=row[1],
            end_time=row[2],
            root_pitch_class=row[3],
            quality=row[4],
            bass_pitch_class=row[5],
            is_passing=bool(row[6]),
            confidence=row[7],
        )
        for row in rows
    )
    beat_times = struct.unpack(f"<{len(beat_blob) // 8}d", beat_blob)
    simple = simplify(events)
    return Analysis(
        id=analysis_id,
        song_id=song_id,
        model_name=model_name,
        chord_events=events,
        simple_chord_events=simple,
        sections=find_sections(simple, beat_times),
        created_at=datetime.fromisoformat(created_at),
    )
