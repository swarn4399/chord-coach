# Chord Coach

A personal practice tool for learning songs by ear at the keyboard. Load a song file, or
play one on any speaker and let Chord Coach listen through the browser's mic, and it
builds a play-along chord chart you can loop and slow down. Switch on Theory to see each
chord's Roman numeral and the common progressions in the song, with *why* they sound good.

Status: **Slices 0–4 are done**: songs are saved, reopened and renamed, and their chords
can be fixed (tasks 4.1–4.6). Theory (Slice 5) is under way: the key, following key
changes (tasks 5.1, 5.1c), each chord's Roman numeral (5.2), the pattern matcher (5.3) and
its explanations (5.4) are done. The theory panel that shows them (5.5) is built and waits
for its listening check. See
[`docs/TASKS.md`](docs/TASKS.md) for exactly what's done and what's next.

## What works today

- **A chart from a file:** upload an audio file and get its chords from the BTC model,
  in a Detailed view (passing chords, 7ths, slash chords) and a Simple one, with
  repeated sections (A, B, ...) marked.
- **A chart from the mic:** record a song playing on a speaker; the chart builds up
  every few seconds while you record and is finalised when you stop.
- **Practice:** play along with the chord under the playhead and the next few coming up,
  loop any chord range or section, and slow down to 75% or 50% without changing the key.
- **Your songs:** every analysed song is saved. Recordings keep their audio; an upload
  reopens as its chart and plays once you pick its file again, which is recognised
  without re-analysing it. Songs can be renamed or deleted, and a recording discarded
  right after it is made.
- **The key:** shown beside the chart for wherever the playhead is, with each key change
  marked on the timeline. It's worked out from the chords, so fixing a chord can change it.
- **Spelling:** chord names are spelled for the key (Db and Bbm in F minor). A recording
  gets this when it stops; while it builds, names use sharps.
- **Theory, when switched on:** each chord shows its Roman numeral in the key under its
  name (V7/V, ♭VII, ii7, ...), and nine common progressions (ii–V–I, doo-wop, ...) are
  marked above the chords. Click one to loop it and read what to listen for and why it
  works.
- **Fixing chords:** loop one chord and press *Fix chord* to pick from the model's
  next-best guesses or any chord. Fixes are saved, marked on the chart and can be undone.
- **Accuracy eval:** BTC is scored against Isophonics annotations of 10 Beatles songs
  (`eval/baseline.json`), and file vs mic on your own recordings of them. Key detection
  is scored on ~200 annotated Beatles, Queen and Carole King songs
  (`eval/baseline-key.json`). A report on your fixes shows where you disagreed with the
  model.

## Running it

Requires [uv](https://docs.astral.sh/uv/) and Node (version pinned in `web/.nvmrc`).

```sh
make setup             # uv sync --locked + npm ci
make fetch-btc-assets  # the BTC model's checkpoint, once (into vendor/btc/assets/, git-ignored)
make serve             # the analysis server on http://localhost:8000
npm --prefix web run dev   # in a second terminal: the page on http://localhost:5173
```

Saved songs live in `data/` (`library.sqlite3`, plus `audio/` for recordings). It is
git-ignored and not backed up: copy the folder to keep your songs, delete it to start
over.

For development:

```sh
make check     # lint, types and tests for both halves — must be green before any commit
make eval      # accuracy on the eval set; needs `make fetch-eval-annotations` and your own
               # audio in eval/data/audio/ (see eval/songs.py)
make eval-mic  # file vs mic: your recordings of eval songs in eval/data/mic/ (reports only)
make eval-key  # key detection on ~200 annotated songs and the eval set's audio
make train-key  # relearn the chord-in-key table the key detector uses (then commit it)
make eval-rwc  # chords on 100 unseen pop songs; needs `make fetch-rwc` (4.1 GB; reports only)
make eval-rock  # keys and numerals against experts' analyses of 186 rock songs; needs
                # `make fetch-rock-corpus` (reports only)
make eval-corrections  # where your chord fixes in data/ disagreed with the model
make gen-types  # regenerate the page's types and fixtures after a contract change
```

## Layout

| Path | What lives there |
|---|---|
| `engine/` | Python engine (analysis, theory, models, library, pipeline, FastAPI server, CLI) |
| `web/` | Browser UI (Vite + React + TypeScript), including audio capture |
| `eval/` | `mir_eval` harness, datasets and the accuracy baseline |
| `scripts/` | Type generation for the page, asset downloads, the `make check` runner |
| `vendor/` | Third-party code: patched BTC-ISMIR19 (see its `VENDORED.md`) and Sonic Annotator |
| `docs/` | Task list, architecture, decision records (ADRs) and daily progress logs |
| `data/` | Your song library (created on first save, git-ignored) |

See [`docs/architecture.md`](docs/architecture.md) for the full target directory tree,
the layer rule, and how future milestones (phone capture, HF Space hosting, fine-tuning)
are designed in as additive seams rather than later rewrites. See
[`docs/decisions/`](docs/decisions/) for the reasoning behind any specific choice.

## License

Not yet licensed. Private while in development.
