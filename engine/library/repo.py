"""The song library: the only module that opens a DB connection.

A `Library` is one folder holding `library.sqlite3` and `audio/`, where mic recordings
keep their audio (ADR-0049). It stores a song with its one analysis: the Detailed chords
and the beats. The Simple view and the sections are recomputed on load (ADR-0050). Each
song keeps a hash of its audio bytes, so a file uploaded again is found (ADR-0051). No
two songs share a title, ignoring case: a rename to a taken title is refused, and a
song saved with one is numbered (ADR-0053). Each chord keeps its runner-up labels, and
the user's fixes are stored apart from the chart and applied on load (ADR-0054).
`open_library` applies `schema.sql` to a new database, brings an older one up to date
with the scripts in `migrations/`, and refuses any other version.
"""

from __future__ import annotations

import hashlib
import sqlite3
import struct
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal

from engine.analysis.corrections import apply_corrections
from engine.analysis.sections import find_sections
from engine.analysis.vocab import QUALITIES, longest_under, simplify
from engine.core.types import Analysis, ChordAlternative, ChordEvent, Correction, Song
from engine.theory.explanations import explained_patterns
from engine.theory.key import detect_keys
from engine.theory.numerals import label_chords

# Must equal the `PRAGMA user_version` at the end of schema.sql.
SCHEMA_VERSION: Final[int] = 3

MAX_TITLE_LENGTH: Final[int] = 200

# The app's library: `data/` at the repo root (ADR-0052).
LIBRARY_FOLDER: Final = Path(__file__).resolve().parents[2] / "data"

_SCHEMA_FILE: Final = Path(__file__).with_name("schema.sql")
# The script that upgrades a library from each older schema version to the next one.
_MIGRATIONS: Final = {2: Path(__file__).with_name("migrations") / "2_to_3.sql"}
_DB_NAME: Final = "library.sqlite3"
_AUDIO_DIR: Final = "audio"
_SONG_COLUMNS: Final = "id, title, duration_seconds, created_at, source, audio_path"
_EVENT_COLUMNS: Final = (
    "id, start_time, end_time, root_pitch_class, quality, bass_pitch_class, is_passing, confidence"
)
_CORRECTION_COLUMNS: Final = (
    "id, start_time, end_time, original_root_pitch_class, original_quality,"
    " original_bass_pitch_class, corrected_root_pitch_class, corrected_quality,"
    " corrected_bass_pitch_class, created_at, note"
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


@dataclass(frozen=True)
class SongFixes:
    """A song's chart as the model made it, before any fix, and the user's fixes to it
    (ADR-0055)."""

    song: Song
    model_chart: tuple[ChordEvent, ...]
    corrections: tuple[Correction, ...]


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

    def load_song(self, song_id: str) -> tuple[SavedSong, Analysis, tuple[Correction, ...]]:
        """A saved song, its analysis with the user's fixes applied and the Simple view and
        sections recomputed from that, and the fixes themselves, earliest in the song first."""
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_SONG_COLUMNS} FROM songs WHERE id = ?", (song_id,)
            ).fetchone()
            if row is None:
                raise KeyError(song_id)
            analysis, corrections = _load_analysis(connection, song_id)
        return self._saved_from_row(row), analysis, corrections

    def add_correction(
        self, song_id: str, start_time: float, end_time: float, root_pitch_class: int, quality: str
    ) -> Correction:
        """Store the user's fix "from start_time to end_time the chord is this one".

        The original is the model's longest chord under the span. Any earlier fix that
        overlaps the span is removed: the newest fix wins. Raises KeyError for an unknown
        song, and ValueError for an unknown quality or a span with no chord under it.
        """
        if quality not in QUALITIES:
            raise ValueError(f"unknown chord quality {quality!r}")
        corrected = ChordEvent(
            start_time=start_time,
            end_time=end_time,
            root_pitch_class=root_pitch_class,
            quality=quality,
        )
        with self._connect() as connection:
            analysis_id = _analysis_id(connection, song_id)
            model = longest_under(_load_events(connection, analysis_id), start_time, end_time)
            if model is None:
                raise ValueError(f"no chord between {start_time} and {end_time}")
            original = ChordEvent(
                id=corrected.id,
                start_time=start_time,
                end_time=end_time,
                root_pitch_class=model.root_pitch_class,
                quality=model.quality,
                bass_pitch_class=model.bass_pitch_class,
            )
            correction = Correction(
                id=corrected.id,
                analysis_id=analysis_id,
                original=original,
                corrected=corrected,
                created_at=datetime.now(UTC),
            )
            connection.execute(
                "DELETE FROM corrections WHERE analysis_id = ? AND start_time < ? AND end_time > ?",
                (analysis_id, end_time, start_time),
            )
            _insert_correction(connection, correction)
        return correction

    def remove_correction(self, song_id: str, correction_id: str) -> None:
        """Undo one of a song's fixes; raises KeyError if the song has no such fix."""
        with self._connect() as connection:
            deleted = connection.execute(
                "DELETE FROM corrections WHERE id = ?"
                " AND analysis_id IN (SELECT id FROM analyses WHERE song_id = ?)",
                (correction_id, song_id),
            ).rowcount
        if deleted == 0:
            raise KeyError(correction_id)

    def song_fixes(self) -> tuple[SongFixes, ...]:
        """Every saved song, newest first, with the model's own chart and the user's fixes,
        for the fix report (ADR-0055). Songs without fixes are included."""
        fixes: list[SongFixes] = []
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {_SONG_COLUMNS} FROM songs ORDER BY created_at DESC, id"
            ).fetchall()
            for row in rows:
                saved = self._saved_from_row(row)
                analysis_id = _analysis_id(connection, saved.song.id)
                fixes.append(
                    SongFixes(
                        song=saved.song,
                        model_chart=_load_events(connection, analysis_id),
                        corrections=_load_corrections(connection, analysis_id),
                    )
                )
        return tuple(fixes)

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
            _run_script(connection, _SCHEMA_FILE)
            version = _user_version(connection)
        while version in _MIGRATIONS:
            _run_script(connection, _MIGRATIONS[version])
            version = _user_version(connection)
        if version != SCHEMA_VERSION:
            raise RuntimeError(
                f"library at {path} is schema version {version}, this code expects {SCHEMA_VERSION}"
            )
    except BaseException:
        connection.close()
        raise
    return connection


def _run_script(connection: sqlite3.Connection, script: Path) -> None:
    # executescript commits any open transaction first; wrapping the script in its own
    # BEGIN/COMMIT means a failure leaves the database as it was.
    connection.executescript(f"BEGIN;\n{script.read_text(encoding='utf-8')}\nCOMMIT;")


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
    connection.executemany(
        "INSERT INTO chord_alternatives"
        " (chord_event_id, rank, root_pitch_class, quality, probability) VALUES (?, ?, ?, ?, ?)",
        [
            (e.id, rank, a.root_pitch_class, a.quality, a.probability)
            for e in analysis.chord_events
            for rank, a in enumerate(e.alternatives, start=1)
        ],
    )


def _load_analysis(
    connection: sqlite3.Connection, song_id: str
) -> tuple[Analysis, tuple[Correction, ...]]:
    analysis_id, model_name, created_at, beat_blob = connection.execute(
        "SELECT id, model_name, created_at, beat_times FROM analyses WHERE song_id = ?",
        (song_id,),
    ).fetchone()
    corrections = _load_corrections(connection, analysis_id)
    events = apply_corrections(_load_events(connection, analysis_id), corrections)
    beat_times = struct.unpack(f"<{len(beat_blob) // 8}d", beat_blob)
    simple = simplify(events)
    keys = detect_keys(events)
    analysis = Analysis(
        id=analysis_id,
        song_id=song_id,
        model_name=model_name,
        chord_events=events,
        simple_chord_events=simple,
        sections=find_sections(simple, beat_times),
        keys=keys,
        chord_labels=label_chords(events, keys),
        simple_chord_labels=label_chords(simple, keys),
        patterns=explained_patterns(simple, keys),
        created_at=datetime.fromisoformat(created_at),
    )
    return analysis, corrections


def _load_corrections(connection: sqlite3.Connection, analysis_id: str) -> tuple[Correction, ...]:
    """An analysis's fixes, earliest in the song first."""
    rows = connection.execute(
        f"SELECT {_CORRECTION_COLUMNS} FROM corrections WHERE analysis_id = ? ORDER BY start_time",
        (analysis_id,),
    ).fetchall()
    return tuple(_correction_from_row(analysis_id, row) for row in rows)


def _analysis_id(connection: sqlite3.Connection, song_id: str) -> str:
    row = connection.execute("SELECT id FROM analyses WHERE song_id = ?", (song_id,)).fetchone()
    if row is None:
        raise KeyError(song_id)
    return str(row[0])


def _load_events(connection: sqlite3.Connection, analysis_id: str) -> tuple[ChordEvent, ...]:
    """The model's Detailed chart, as it was saved, in time order."""
    alternatives: dict[str, list[ChordAlternative]] = {}
    for event_id, root, quality, probability in connection.execute(
        "SELECT chord_event_id, a.root_pitch_class, a.quality, probability"
        " FROM chord_alternatives AS a JOIN chord_events AS e ON e.id = a.chord_event_id"
        " WHERE e.analysis_id = ? ORDER BY chord_event_id, rank",
        (analysis_id,),
    ):
        alternatives.setdefault(event_id, []).append(
            ChordAlternative(root_pitch_class=root, quality=quality, probability=probability)
        )
    rows = connection.execute(
        f"SELECT {_EVENT_COLUMNS} FROM chord_events WHERE analysis_id = ? ORDER BY start_time",
        (analysis_id,),
    ).fetchall()
    return tuple(
        ChordEvent(
            id=row[0],
            start_time=row[1],
            end_time=row[2],
            root_pitch_class=row[3],
            quality=row[4],
            bass_pitch_class=row[5],
            is_passing=bool(row[6]),
            confidence=row[7],
            alternatives=tuple(alternatives.get(row[0], ())),
        )
        for row in rows
    )


def _insert_correction(connection: sqlite3.Connection, correction: Correction) -> None:
    original, corrected = correction.original, correction.corrected
    connection.execute(
        f"INSERT INTO corrections (analysis_id, {_CORRECTION_COLUMNS})"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            correction.analysis_id,
            correction.id,
            corrected.start_time,
            corrected.end_time,
            original.root_pitch_class,
            original.quality,
            original.bass_pitch_class,
            corrected.root_pitch_class,
            corrected.quality,
            corrected.bass_pitch_class,
            correction.created_at.isoformat(),
            correction.note,
        ),
    )


def _correction_from_row(analysis_id: str, row: tuple[Any, ...]) -> Correction:
    """A stored fix as the contract's Correction: two chords over the fix's span, both
    with the fix's id, so the chart's fixed chord can be told apart."""
    correction_id, start, end, *labels, created_at, note = row
    original_root, original_quality, original_bass, root, quality, bass = labels
    return Correction(
        id=correction_id,
        analysis_id=analysis_id,
        original=ChordEvent(
            id=correction_id,
            start_time=start,
            end_time=end,
            root_pitch_class=original_root,
            quality=original_quality,
            bass_pitch_class=original_bass,
        ),
        corrected=ChordEvent(
            id=correction_id,
            start_time=start,
            end_time=end,
            root_pitch_class=root,
            quality=quality,
            bass_pitch_class=bass,
        ),
        created_at=datetime.fromisoformat(created_at),
        note=note,
    )
