# Chord Coach — rules for working in this repo

## RULE #1

**Only build what has been approved.** Do not over-engineer for improbable edge cases.
If anything needs to change on the fly — scope, design, dependencies, a task's approach,
or anything not in the approved plan / `docs/TASKS.md` — **stop and run it by the user
first.** Don't implement it and then report it.

This applies to every session in this repo, regardless of which task is active.

## Architecture rules

The engine is layered, strictly bottom-up:

```
engine.core  <-  engine.analysis / engine.theory / engine.models  <-  engine.library / engine.pipeline  <-  engine.server / engine.cli
```

- `core` is the only layer every other layer may depend on. It imports nothing else
  from `engine`.
- `analysis`, `theory` and `models` are independent siblings: none of the three may
  import either of the others. Each depends only on `core`'s types. `analysis` and
  `theory` are pure — no I/O, no database, no network. `models` is the one exception:
  a `ChordModel` implementation inherently reads a checkpoint file and the audio it's
  given, so "no I/O" was never a real constraint on this layer (see ADR-0022) — it
  still may not touch the database (that's `library`'s job alone) or make network
  calls.
- `library` is the **only** layer allowed to touch the database. Nothing outside
  `engine/library/repo.py` opens a DB connection.
- `server` and `cli` are the two top-level adapters, side by side: each may import any
  layer below it, neither may import the other, and nothing may import them. `cli` is
  `chord-coach analyze` (`engine/cli.py`, see ADR-0029).
- `pipeline` (`engine/pipeline.py`) is the one place that chains models and analysis
  together; `server` and `cli` both call it (ADR-0032).
- `models` exposes chord recognition only through the `ChordModel` protocol
  (`engine/models/base.py`) — never import a concrete model (`btc.py`, `chordino.py`)
  from outside `engine/models/`; get one by name from `registry.load_model`
  (`engine/models/registry.py`, see ADR-0027).
- This is enforced mechanically, not just by convention: `make check` runs
  `lint-imports` (import-linter, configured in `pyproject.toml` under
  `[tool.importlinter]`) against these layers. A module importing "up" the hierarchy
  fails the build.

## Contract rules

Changes to any of the following need **user approval first** (Rule #1), plus an ADR
in `docs/decisions/` and a version bump on the thing that changed:

- the pydantic contract types: every type in `engine/core/types.py` (`Song`, `ChordEvent`,
  `Analysis`, `KeyStretch`, `ChordLabel`, `Correction`, ...)
- the WebSocket protocol (`engine/server/protocol.py`)
- the DB schema (`engine/library/schema.sql`)

## Testing rules

- Every task ships with tests. No task is done until `make check` passes.
- Bug fix = failing test first, then the fix.
- Every model or analysis change also runs `make eval` against `eval/baseline.json`,
  and every key-detection change runs `make eval-key` against `eval/baseline-key.json`
  — no silent accuracy regressions.

## Code style

- Python: fully typed, `mypy --strict` on `engine/` and `tests/`. `ruff format` +
  `ruff check` (see `[tool.ruff]` in `pyproject.toml` for the enabled rule sets).
- TypeScript: `strict` mode in `web/tsconfig*.json`. Linted with **oxlint**
  (`npm --prefix web run lint`, run with `--deny-warnings` since oxlint's default exit
  code ignores warnings). The Vite template's default changed from eslint to oxlint
  after this plan was written; see `docs/decisions/` for why oxlint was kept.
- No dead code, no commented-out code, no speculative abstractions.
- Functions stay under ~50 lines. One reason to change per module.

## Workflow rules

- Work one task from `docs/TASKS.md` at a time.
- Per task: run `make check` → update `docs/decisions/` if a decision was made →
  commit with a conventional-commit message.
- Never skip hooks (`git commit --no-verify` defeats the enforcement this file
  describes). CI also re-runs `pre-commit run --all-files` as a backstop in case a
  hook was skipped locally.

## Don'ts

- No `yt-dlp` in the default build.
- No audio files in git (`*.wav`, `*.mp3`, `*.flac`, `*.m4a`, … — see `.gitignore`;
  `check-added-large-files` in pre-commit is the mechanical backstop).
- No secrets outside `.env` (`.env` is git-ignored; gitleaks scans every commit).
