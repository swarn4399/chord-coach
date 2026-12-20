# 0052. Save and reopen: every analysed song is saved, and listed on the page

**Status:** Accepted
**Date:** 2026-12-20

## Context

Task 4.4 puts the library (ADR-0049 to ADR-0051) behind the page. Until now a recording
lived only in the page, so a reload or a new recording lost it (raised in 3.3b's design
for a song caught once, e.g. off the radio). Saving needs the audio bytes, the Detailed
chords, the **beat times** and the source together, and the beats exist only on the
server during analysis: the `Analysis` sent to the page doesn't carry them.

## Decision

Decided with the user on 2026-12-20, one question at a time:

- **Every analysed song is saved, as it is analysed.** `POST /analyze` first calls
  `find_song` on the uploaded bytes: a saved file gets its saved chart back without
  running the model (even if another `model` was asked for). Otherwise it analyses and
  saves, titled by the file name without its extension, with its length from
  `librosa.get_duration`. `/record` saves a finished recording before sending
  `StoppedMessage`, titled *Recording 20 Dec 2026, 14:05* (server local time). An empty
  recording, or one whose final analysis failed, isn't saved. Saving inside the analysis
  requests, rather than through a separate `POST /songs`, is what spares the server from
  holding unsaved charts and beats between requests.
- **A Discard button** appears right after a recording is saved, beside "Saved to your
  songs", so a recording started by mistake costs one click. A save button was rejected:
  forgetting it would lose a recording that can't be made again, and it needed a
  protocol change. No minimum length either: any cut-off is arbitrary.
- **Reopening an upload** shows its saved chart at once, with "Pick the file
  *let_it_be* to play along" and a file input. Picking it goes through the normal
  upload, which the hash recognises, so playback starts without a model run; another
  file simply becomes the new song. A mic song reopens with its audio.
- **API:** `GET /songs` (`[SongListing {song, source}]`, newest first),
  `GET /songs/{id}` (`OpenedSong {song, source, analysis}`), `GET /songs/{id}/audio`
  (a mic song's FLAC; 404 for an upload) and `DELETE /songs/{id}`, in
  `engine/server/songs.py`. The two response models go through `make gen-types` like the
  WebSocket messages. `Analysis.song_id` is now the saved song's id; the WebSocket
  messages are unchanged in shape, so the protocol stays at v2.
- **Mic audio is 16-bit FLAC**: lossless, about half the size of a 16-bit WAV, written
  by `soundfile`, which the pipeline already uses, and played by every current browser.
- **The library is `data/` at the repo root**, found from the server's own location and
  provided as a FastAPI dependency (`get_library`), so tests swap in a temporary folder.
- **The page:** a "Your songs" list under the upload and record controls, each row with
  title, date, length, a mic/file tag and Delete (which asks first). Clicking a title
  opens the song, and the open one is highlighted. The list refreshes after every save
  and delete, and is disabled while a song is analysed or recorded, or the server is
  offline. Deleting the open song clears the page.

## Implementation notes

Where the build differs from the plan agreed before it:

- `ProgressiveAnalysis.finish()` returns the beats with the final chart, for saving.
- `ChordPanel` shows its "first chords coming" and "dashed chords may still change"
  notes only for a live chart (`committedUntil` not null), since an opened upload is the
  first chart without playback that isn't a recording.
- The generated TypeScript `Song` has an optional `id` (it has a default when built);
  `songs.ts`'s `songId` reads it once, rather than changing the generator for every type.
- `tests/server/conftest.py` gives every server test a temporary library. mypy refused a
  second module named `conftest` beside `tests/hooks/conftest.py`, so the test folders
  became packages (an empty `__init__.py` in each), and the three imports of
  `fake_model` became `tests.server.fake_model`.

## Alternatives considered

- A Save button, or saving only mic recordings on request.
- Splitting analyse and save into two requests.
- WAV (float32 or 16-bit) for recordings, or a lossy format.
- A setting or environment variable for the library folder.
- Opting each server test module into a temporary library, or changing mypy's config.

## Consequences

- Uploaded songs cost a few tens of KB each; mic recordings about 1.3-1.6 MB a minute.
- Songs can't be renamed yet; a recording keeps its time-based name. A small follow-up.
- From now on users can have real libraries, so the next schema change needs a
  migration (ADR-0051).
