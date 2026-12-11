# 0029. `chord-coach analyze`: a CLI adapter layer beside `server`

**Status:** Accepted; the server reuses the pipeline via `engine/pipeline.py`, not the CLI ([0032](0032-pipeline-layer-and-analyze-endpoint.md))
**Date:** 2026-12-10

## Context

Task 1.7 asked for a CLI, `chord-coach analyze song.mp3`. Like the future server, it
wires a registered model, beat tracking, `segment()` and the Simple/Detailed views
together, but the import-linter layer list had no place for a second entry point.
How it prints the chart also needed deciding, since the user reads it while listening
for the 🎧 gate.

## Decision

Decided with the user on 2026-12-10:

- **The CLI is `engine/cli.py`, a top layer beside `server`** (`server | cli` in
  `[tool.importlinter]`). It may import every layer below it, and nothing may import it.
  It's exposed as `[project.scripts] chord-coach = "engine.cli:main"`.
- **The chart is a timestamped list of player-facing chord symbols**: one line per chord
  (`0:04.2  Am7`), with `(passing)` marked in `--detailed`. Simple is the default view
  (ADR-0005). `--model` picks any registered model (default `btc`).
- **Chord symbols come from `vocab.chord_symbol`** (`Am7`, `Bm7b5`, `F#`). Roots are
  always spelled with sharps; key-aware spelling (Db vs C#) belongs to the theory layer
  (Slice 5).

## Alternatives considered

- A bar-by-bar beat grid (`| C . . . | Am . G . |`): closer to a lead sheet, but it
  assumes 4/4 and inherits every beat-tracking error.
- Printing raw Harte labels (`A:min7`): less code, harder to play along with.
- Putting the CLI inside `engine/server/`: no linter change, but a misleading package
  name.

## Consequences

The CLI is the reference for the pipeline that task 2.1's `/analyze` endpoint will
expose. Both adapters should call the same steps, so the CLI's `analyze()` is the
piece 2.1 is expected to reuse. CLAUDE.md's layer diagram does not yet list `cli`;
docs/architecture.md does.
