# Chord Coach

A personal practice tool for learning songs by ear at the keyboard. A song plays on any
speaker, Chord Coach listens through the browser's mic and builds a play-along chord chart
with passing chords and theory labels explaining *why* the transitions sound good.

Status: **Slice 0 — foundation.** No features yet.

## Layout

| Path | What lives there |
|---|---|
| `engine/` | Python engine (analysis, theory, models, library, FastAPI server) |
| `web/` | Browser UI (Vite + React + TypeScript), including audio capture |
| `eval/` | `mir_eval` harness, datasets and the accuracy baseline |

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Node (version pinned in `web/.nvmrc`).

```sh
make setup     # uv sync --locked + npm ci
make check     # lint, types and tests for both halves — must be green before any commit
```

## License

Not yet licensed. Private while in development.
