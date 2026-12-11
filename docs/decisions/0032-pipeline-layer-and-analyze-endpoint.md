# 0032. `engine/pipeline.py` layer and the `POST /analyze` endpoint

**Status:** Accepted
**Date:** 2026-12-11

## Context

Task 2.1 asked for a FastAPI `/analyze` upload endpoint "using the same pipeline" as
the CLI. ADR-0029 expected the server to reuse the CLI's `analyze()`, but `server` and
`cli` are independent sibling layers, so the import-linter rule forbids `server` from
importing `cli`. The endpoint's response shape and the server dependencies also needed
deciding.

## Decision

Decided with the user on 2026-12-11:

- **A new `pipeline` layer, `engine/pipeline.py`, beside `library`.** Layers are now
  `server | cli` -> `library | pipeline` -> `analysis | theory | models` -> `core`.
  `pipeline.analyze(audio, model)` holds the one copy of model -> beat tracking ->
  `segment()`, and both adapters call it. It takes a `ChordModel` rather than a name,
  so the server can load each model once.
- **`POST /analyze` returns the existing `Analysis` contract type** with Detailed events.
  The request is a multipart `file` plus an optional `?model=` (default `btc`; an unknown
  model returns 422). `song_id` is a fresh id with no stored `Song` behind it until the
  library exists (Slice 4). No contract change; the TS type already exists.
- **Dependencies:** `fastapi`, `python-multipart` (required for uploads) and `uvicorn`
  (`make serve`) at runtime; `httpx` in dev for FastAPI's `TestClient`.

Implementation choices:

- The upload is written to a temporary file that keeps its extension, so the decoder
  can tell the format, and the file is deleted once analysed.
- The endpoint is a plain (sync) function, so FastAPI runs the CPU-heavy analysis in its
  thread pool instead of blocking the event loop.
- Models are cached per process (`functools.cache`), because BTC's checkpoint takes
  seconds to load.

## Alternatives considered

- Duplicating the three-line pipeline in the server: no layer change, but two copies
  that can drift apart.
- A new `{song, analysis}` response type: a contract change (schema version bump,
  regenerated TS types) for data the web player doesn't need yet.

## Consequences

- Unreadable audio is not handled specially yet: a corrupt upload returns a 500 error.
- No upload size limit and no CORS. The web player (2.2) can call the API through
  Vite's dev proxy.
- Simple view isn't in the response; the Simple/Detailed toggle is task 2.6.
