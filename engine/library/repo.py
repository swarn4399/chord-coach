"""The song library's database access: the only module that opens a DB connection.

`open_library` applies `schema.sql` to a new database and refuses one written by a
different schema version. There are no migrations yet (ADR-0015, ADR-0049).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Final

# Must equal the `PRAGMA user_version` at the end of schema.sql.
SCHEMA_VERSION: Final[int] = 1

_SCHEMA_FILE: Final = Path(__file__).with_name("schema.sql")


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
