# 0053. Renaming songs, with titles unique ignoring case

**Status:** Accepted
**Date:** 2026-12-20

## Context

Trying 4.4 showed that a recording's time-based name (*Recording 20 Dec 2026, 14:05*)
is hard to tell apart in "Your songs". Task 4.4b adds renaming. The `title` column
already exists, with a `CHECK` that it isn't empty.

## Decision

Decided with the user on 2026-12-20:

- **Any saved song can be renamed**, uploads as well as recordings; only the title
  changes. The date, chords and audio file (named by id) stay as they are.
- **Titles are trimmed, 1 to 200 characters, and unique ignoring case.** The user chose
  uniqueness: two songs with the same name in the list would be confusing. *Let It Be*
  and *let it be* count as the same; a song may change the case of its own title.
- **Enforced in `repo.py`, not the database.** `rename_song` checks inside the same
  transaction as its update (`ValueError` for an empty or long title,
  `TitleTakenError` for a taken one). A `UNIQUE` constraint would be schema v3, which
  now needs a migration (ADR-0051), and that migration would fail on any duplicates
  already saved, such as two recordings from the same minute. Those stay until renamed.
- **Automatic titles are numbered** when taken: `save_song` saves *Help! (2)*, then
  *(3)*, so saving never fails over a name.
- **API:** `PATCH /songs/{id}` with `RenameSong {title}`, returning the `SongListing`;
  409 with *"A song called '…' already exists"* for a taken title, 422 for an empty or
  long one, 404 for an unknown song.
- **The page:** a Rename button on each row turns the title into a text box with the
  title selected. Enter saves; Esc or clicking away cancels, so a stray click renames
  nothing. A refused title stays in the box with the reason beside it. The page's box
  stops at 200 characters, repeating the library's limit. After a recording is saved
  the note reads *"Saved to your songs. Rename · Discard"*; Rename there opens the same
  box on that song's row.

## Alternatives considered

- Duplicate titles allowed, songs told apart by date and length.
- A `UNIQUE` constraint in the schema.
- Refusing to save a song whose automatic title is taken.
- Renaming by double-clicking the title, which clashes with clicking it to open the song.
- Saving when the box loses focus, as file explorers do.

## Consequences

- Comparing titles reads every other song's title per save or rename: fine for a
  personal library of hundreds of songs.
- An upload whose file name is over 200 characters keeps it as its automatic title, and
  can only be renamed to something shorter.
