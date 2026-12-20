# 0049. Library schema v1: only what can't be recomputed

**Status:** Accepted; the schema is now v2, which adds a file hash instead of a
Chromaprint fingerprint ([0051](0051-file-hash-not-chromaprint.md))
**Date:** 2026-12-19

## Context

Task 4.1 creates `engine/library/schema.sql`, the first DB schema, which is a contract
under CLAUDE.md. ADR-0008 set the outline: SQLite, a Chromaprint fingerprint, raw frame
probabilities, the derived chart, and corrections in a table of their own. Designing the
tables raised what each stored thing is for, and several items turned out not to be
needed yet or not to be needed at all.

## Decision

Decided with the user on 2026-12-19, one question at a time:

- **Scope:** 4.1 is `schema.sql` plus `repo.open_library(path)`, which opens a database,
  turns on foreign keys and applies the schema to an empty one. Saving and loading songs
  are 4.2's. The tests reach the database only through `open_library` (CLAUDE.md: only
  `repo.py` opens connections).
- **Four tables:** `songs`, `analyses`, `chord_events`, `corrections`, all `STRICT`, with
  `CHECK` constraints mirroring the contract's (pitch classes 0-11, lowercase quality, end
  after start, confidence 0-1). UUID string ids and ISO-8601 UTC timestamps, as in
  `engine/core/types.py`. Deleting a song deletes its analyses, chords and corrections.
- **The chart:** the Detailed `ChordEvent`s, one row each, plus the beat grid as a
  little-endian float64 blob on `analyses`, which `find_sections` needs. The Simple view
  and the sections are recomputed on load, as ADR-0037 and ADR-0045 already said.
- **No frame probabilities**, which reverses that part of ADR-0008. A saved song's audio
  is available whenever it is open, so the model can be run again (~4 s); the eval set
  and fine-tuning need audio and correct chords, not the old probabilities; and they
  would cost ~1.75 MB per song (170 classes at ~10.8 frames a second).
- **Audio only for mic recordings**, as files at `data/audio/<song id>.<ext>`;
  `songs.audio_path` is set only for `source = 'mic'` (a `CHECK` enforces it). An
  uploaded file is already on the user's device, so reopening one means picking it
  again; the browser never tells the server where a file lives. Files rather than blobs
  because audio is the bulk of the data and the page needs to seek in it.
- **A correction is a relabel of one chord as it was shown, in either view:** "from
  `start_time` to `end_time` the chord is the corrected one; the model showed the
  original". It is stored as that span with both labels (root, quality, bass), not as a
  pointer to a Detailed row, because a Simple chord isn't stored and may cover several
  Detailed ones. It keeps the chord's timing. One correction per span: correcting it
  again replaces the earlier one. The span-and-label shape is also the `.lab` format the
  eval set uses.
- **Versioning:** `PRAGMA user_version = 1`, mirrored by `repo.SCHEMA_VERSION` (a test
  checks they agree). A database with another version is refused with an error naming
  both; there is no migration code yet (ADR-0015).
- **Location:** the library is one folder, `data/`: `data/library.sqlite3` and
  `data/audio/`, all git-ignored. `open_library` takes the path, so tests use a temporary
  folder; where the server finds it is decided in 4.4.

## Alternatives considered

- Merging 4.1 into 4.2: the schema would be reviewed only inside a large diff.
- Storing the Simple view and sections: goes stale when their rules change.
- Chord events as one JSON blob per analysis: the database can't check them.
- Frame probabilities as a float32 blob, as JSON, or as `.npy` files: kept data for a
  4 s recomputation.
- Copying uploaded audio into the library, or keeping it as a blob in SQLite.
- A correction pointing to a Detailed chord row: doesn't fit a correction made in the
  Simple view.
- Keeping every correction as history: 4.6 would need a rule to pick the latest.
- A `schema_version` table, a migrations tool, or the library in `%APPDATA%`.

## Consequences

Left to later tasks, by decision:

- **4.3** adds the fingerprint column (and schema version 2), and decides what a match
  does in the app. Chromaprint is built to recognise the same recording as a file, so
  whether it matches a mic re-recording has to be measured there.
- **4.4** decides where the server finds the library and the mic recordings' file format.
- **4.5** decides how the top 3 candidates are produced (rerun the model, or add a table)
  and what a correction made in the Simple view maps to. Splitting, merging, adding or
  retiming chords aren't covered by v1 corrections.
- **4.6:** a correction only says where the model was wrong. Scoring a model on a song
  needs every chord in it known right, so using corrections as eval data means songs the
  user has checked all the way through. Whether that is worth the user's time is 4.6's
  decision.
- The contract's `Correction` holds two whole `ChordEvent`s; the table keeps their span
  and labels, not their ids, `is_passing` or `confidence`. 4.2 decides how the two map.
- An uploaded song's saved chart can't be played if the user deletes the original file.
