# 0012. Python environment: uv-managed 3.11, locked, `--locked` everywhere

**Status:** Accepted
**Date:** 2026-12-09

## Context

The development machine's system Python is 3.14; audio/ML dependencies (BTC and
friends) may not have wheels for it yet, and the project shouldn't drift against the
user's other Python work on the same machine.

## Decision

`uv` manages a pinned Python 3.11 interpreter via `.python-version`, independent of
the system interpreter. `uv.lock` with hashes is committed. `uv sync --locked` runs in
both CI and local setup, so the lockfile is a reproducibility guarantee, not a
suggestion. If `madmom` fails to build on Windows once beat-tracking is implemented,
stop and ask the user before silently falling back to librosa's beat tracker.

## Alternatives considered

- Use the system Python 3.14 directly — rejected: wheel availability risk, and no
  isolation from the user's other projects.
- Conda — rejected: heavier, and the user already standardized on `uv`.

## Consequences

Task 1.1 (vendoring/patching BTC for py3.11) exists specifically because of this pin.
A future `madmom` build failure is a stop-and-ask moment under Rule #1, not a silent
substitution.
