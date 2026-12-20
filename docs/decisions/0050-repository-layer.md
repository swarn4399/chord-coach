# 0050. Repository layer: a `Library` folder that saves, lists, loads and deletes songs

**Status:** Accepted
**Date:** 2026-12-20

## Context

Task 4.2 builds the repository over the 4.1 schema (ADR-0049), gated by tests on a
temporary database. The next tasks that use it are 4.4 (save and reopen) and 4.5
(corrections). The server handles requests on several threads, the library holds both a
database and mic recordings' audio files, and the `Correction` contract (two whole
`ChordEvent`s) doesn't match the corrections table (a span and two chords).

## Decision

Decided with the user on 2026-12-19 and 2026-12-20:

- **Scope:** save, list, load and delete songs. Corrections' repository functions, and
  how the `Correction` contract maps to the table, move to 4.5: the answer depends on
  how a chord is corrected in the Simple view, and nothing uses `Correction` yet. Delete
  is in v1 so the library can shrink, and because only `repo.py` can remove a song's
  rows and audio file together.
- **Shape:** `Library(folder)` owns `folder/library.sqlite3` and `folder/audio/`. Each
  method opens a connection with `open_library`, works in one transaction and closes
  it, so a `Library` can be shared between the server's threads without a lock.
  Callers never see a connection or a file layout.
- **Load** returns a `SavedSong` and a full `Analysis`, with the Simple view and the
  sections recomputed by `simplify` and `find_sections` (the layer rules let `library`
  use `analysis`). **Save** takes the `Song`, the `Analysis`, the beat times and the
  source; it stores the song, the Detailed chords and the beats, and refuses an
  analysis for another song. Ids round-trip, and since `simplify` copies Detailed
  chords, the Simple view reloads identically too.
- **The source lives in `SavedSong(song, source, audio_file)`**, a library-level record,
  not in the `Song` contract. 4.4 decides whether the page needs it.
- **Mic audio:** `save_song` takes the bytes and a file extension and writes
  `audio/<song id><suffix>` before inserting the rows, removing it if the insert fails.
  The file is created exclusively, so a clashing song id can't cost an existing song its
  audio. `delete_song` deletes the rows, then the file. The format stays 4.4's decision.
- **One analysis per song in v1**, enforced by `save_song` creating both together; there
  is no "add an analysis" function. The schema is unchanged and already allows more.
- An unknown song id raises `KeyError`. `list_songs` returns songs newest first and
  doesn't build analyses.

## Alternatives considered

- Corrections functions now: decides 4.5's correction design inside 4.2.
- Plain functions taking a connection: the server would manage connections and threads.
- One long-lived connection: needs thread sharing and a lock, for no measurable gain.
- Load returning the stored parts for the server to assemble: a third place building an
  `Analysis`, and the "what's recomputed" rule outside the library.
- Save taking the pipeline's `Chart`: `library` may not use `pipeline`.
- `source` in the `Song` contract now: a contract change before any caller needs it.
- The library encoding samples itself, or the caller writing the file: decides 4.4's
  format now, or splits file handling across two places.
- Several analyses per song, or a `UNIQUE` constraint forbidding them: code for a
  feature nobody asked for, or a schema change to forbid what no code does.

## Consequences

- The repository is complete for songs only; 4.5 adds corrections.
- A crash between writing a mic file and committing its rows can leave an orphan file in
  `audio/`. Rare and harmless; no cleanup code for it.
- The server still builds an `Analysis` in two places (`/analyze`, live recording) and
  now the library in a third; each uses the same `simplify` and `find_sections`.
