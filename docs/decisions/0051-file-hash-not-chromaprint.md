# 0051. A file hash recognises a re-uploaded song; Chromaprint is left out

**Status:** Accepted
**Date:** 2026-12-20

## Context

Task 4.3 was "fpcalc fingerprint", gated on matching a re-recorded song, and ADR-0049
left it to decide what a match does and whether Chromaprint matches a mic re-recording at
all. Chromaprint fingerprints a *recording*: it survives re-encoding and volume changes,
but not room noise, echo or a clip that starts mid-song, and it can't match a different
performance. A user playing a song themselves is a different performance, and the only
mic case it could match, a speaker playing the track, is where it is weakest. It also
needs `fpcalc`, an external tool with a fetch script and a build step of its own.

The case that does happen is a user uploading the same file again: today that reruns
the model and shows a chart without the user's corrections.

## Decision

Decided with the user on 2026-12-20, one question at a time:

- **4.3 is a file hash, not Chromaprint.** Each song stores the SHA-256 of its audio
  bytes as 64 lowercase hex characters, in `songs.file_hash TEXT NOT NULL UNIQUE`. The
  same bytes always find the song; any changed byte finds nothing. No Chromaprint
  measurement was run: the expected result didn't justify it.
- **Engine only.** `Library.find_song(audio) -> SavedSong | None` is the lookup, and the
  `UNIQUE` constraint refuses a second save of the same bytes (`sqlite3.IntegrityError`;
  callers look up first). What the app does on a match is 4.4's, which builds the save
  and reopen UI that a match leads to.
- **The library owns the hashing.** `save_song` now always takes the audio bytes and
  hashes them; `source` decides what else happens: a mic recording keeps its file, an
  upload doesn't. Callers never see a hash, so none can hash differently or forget to.
  This changes the `save_song` described in ADR-0050: `audio` is required, and the
  "only a mic recording passes audio" `ValueError` is gone, since the source alone now
  decides whether a file is written. Mic recordings are hashed too; it costs nothing and
  keeps the column free of special cases.
- **Schema v2 replaces v1 in place, with no migration.** `user_version` and
  `repo.SCHEMA_VERSION` are 2, and a v1 database is refused by the existing version
  check. No real v1 library exists: nothing outside `engine/library/` opened one, and
  there is no `data/` folder. A migration couldn't fill the hash for uploads anyway,
  since their audio was never kept.

## Alternatives considered

- Chromaprint via `fpcalc`, as planned: a new external tool for a match that a mic
  recording would rarely produce.
- Measuring Chromaprint on the five mic recordings first: an hour to confirm the expected
  answer.
- Wiring a match into the server and page in 4.3: half of 4.4's UI, built before a save
  button exists.
- Callers hashing and passing the hash to the library.
- A v1-to-v2 migration, which would have made `file_hash` nullable.

## Consequences

- Recognising a song from a new mic recording ("what song is this?") is not a feature.
  If it becomes one, Chromaprint comes back with its own design and a measurement.
- A re-encoded or trimmed copy of a file is a different file to the library.
- The first schema change after 4.4 lets users save songs needs a migration; from then
  on a refused library would mean lost songs.
