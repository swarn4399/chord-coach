# Chord Coach

A personal practice tool for learning songs by ear at the keyboard. Load a song file, or
play one on any speaker and let Chord Coach listen through the browser's mic, and it
builds a play-along chord chart you can loop and slow down. Switch on Theory to see each
chord's Roman numeral and the common progressions in the song, with *why* they sound good.

![A song plays and the current chord changes with it. A click on a ii–V–I progression in the timeline loops it, and a card opens explaining why it works.](docs/images/demo.gif)

*Play along, click a progression to loop it, and read why it works. The song is a short tune
made for this demo; [real songs are harder](#how-accurate-is-it).*

![The chart with a ii–V–I looped: Dm, G and C are highlighted, G is playing, and the card says to listen for the B in the G chord rising to C.](docs/images/explanation.png)

**Status:** it works end to end, from a file or the mic to a chart you can practise with,
fix and save. The explanations still wait for a check at a real keyboard. See
[`docs/TASKS.md`](docs/TASKS.md) for what's done and what's next.

## How accurate is it?

On 100 pop songs outside the chord model's listed training data, this is the share of each
song's time it gets right:

| | Average | Half of all songs score |
|---|---|---|
| Major or minor chord | **81%** | 77–88% |
| Chords including 7ths | **68%** | 60–78% |

- **A few songs go badly wrong:** 3 of the 100 scored below 50% on major or minor chords.
- **Through a mic** it loses 2 to 3 points on major or minor chords and under 1 on 7ths,
  measured on 5 songs in one room.
- **The key note** matches an expert's 89% of the time on 186 rock songs, given that expert's
  chords. Two experts agree 97% of the time.
- **Not tested:** jazz, blues and Indian film music. The 100 songs are studio pop, mostly in
  the style of 1990s Japanese pop.

When a chord is wrong, you can fix it in three clicks. The full results are in
[ADR-0064](docs/decisions/0064-wider-accuracy-checks.md) (new songs and keys) and
[ADR-0063](docs/decisions/0063-mic-tone-correction.md) (the mic).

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
- **From the keyboard:** Space plays and pauses, and the arrow keys move along the timeline.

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
| `docs/` | Task list, architecture, and decision records (ADRs) |
| `data/` | Your song library (created on first save, git-ignored) |

See [`docs/architecture.md`](docs/architecture.md) for the full target directory tree,
the layer rule, and how future milestones (phone capture, HF Space hosting, fine-tuning)
are designed in as additive seams rather than later rewrites. See
[`docs/decisions/`](docs/decisions/) for the reasoning behind any specific choice.

## License

[MIT](LICENSE) for this project's own code. Work by others keeps its own terms:

- **BTC**, the chord model in `vendor/btc/`, is MIT, © 2019 Jonggwon Park
  ([licence](vendor/btc/LICENSE)).
- **Two Claude Code skills** in `.claude/skills/` are adapted from pstack-claude, also MIT
  ([licence](.claude/skills/LICENSE-pstack-claude)).
- **The songs and annotations used for testing** aren't in this repo. The fetch scripts
  download them from their sources, and some are non-commercial or state no licence.
