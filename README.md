# Chord Coach

A personal practice tool for learning songs by ear at the keyboard. A song plays on any
speaker, Chord Coach listens through the browser's mic and builds a play-along chord chart
with passing chords and theory labels explaining *why* the transitions sound good.

Status: **Slice 1 — file → chart + eval**, in progress. See
[`docs/TASKS.md`](docs/TASKS.md) for exactly what's done and what's next.

## Layout

| Path | What lives there |
|---|---|
| `engine/` | Python engine (analysis, theory, models, library, FastAPI server) |
| `web/` | Browser UI (Vite + React + TypeScript), including audio capture |
| `eval/` | `mir_eval` harness, datasets and the accuracy baseline |
| `vendor/` | Patched third-party code (currently BTC-ISMIR19) - see its own `VENDORED.md` |

See [`docs/architecture.md`](docs/architecture.md) for the full target directory tree,
the layer rule, and how future milestones (phone capture, HF Space hosting, fine-tuning)
are designed in as additive seams rather than later rewrites. See
[`docs/decisions/`](docs/decisions/) for the reasoning behind any specific choice.

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Node (version pinned in `web/.nvmrc`).

```sh
make setup     # uv sync --locked + npm ci
make check     # lint, types and tests for both halves — must be green before any commit
```

## License

Not yet licensed. Private while in development.
