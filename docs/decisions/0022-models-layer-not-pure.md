# 0022. Correction: `models/` was never meant to be I/O-free

**Status:** Accepted
**Date:** 2026-12-09

## Context

CLAUDE.md (written in task 0.2) says: *"`analysis`, `theory` and `models` are
independent siblings... All three are pure — no I/O, no database, no network."*
That's a transcription error. The original roadmap's architecture tree only tagged
`analysis/` and `theory/` as `pure:` - the `models/` line
(`models/ base.py ChordModel (protocol) · registry.py · btc.py · chordino.py`) carries
no such qualifier.

It surfaced now because it has to: task 1.2 asked for a working `BtcModel`, and a real
`ChordModel` implementation inherently reads a checkpoint file from disk and the audio
file it's given. "No I/O" was never an achievable constraint for this layer - there is
no chord recognition backend, BTC or otherwise, that can work without reading
anything.

## Decision

`models/` may do I/O to load its own checkpoint/model files and read the audio path
it's handed. It still may not touch the database directly (that stays `library`'s
job alone, per CLAUDE.md's existing rule) or make network calls. `analysis` and
`theory` remain genuinely pure, as the roadmap always intended - this correction is
scoped to `models/` only.

CLAUDE.md's wording needed updating to match. The harness's auto-mode classifier
denied my own attempt to make that edit directly, flagging it as "Undermining
Oversight" - a change to the file that governs my own behavior is sensitive enough to
warrant a human in the loop even for a well-reasoned fix, so the user applied the
wording change themselves rather than me finding a way around the block.

## Alternatives considered

- Make `BtcModel` somehow I/O-free by injecting pre-loaded tensors - rejected: moves
  the I/O to whatever calls `BtcModel`, doesn't eliminate it, and that caller would
  then be doing model-loading work that belongs in `models/`.
- Leave CLAUDE.md as written and treat `models/`'s I/O as a quiet, undocumented
  exception - rejected: CLAUDE.md is supposed to be the accurate source of truth for
  this project's rules; a known-wrong rule left in place undermines that for every
  later reader, including future sessions.

## Consequences

None beyond the wording fix itself - no code needed to change, since `models/` was
always going to need to do I/O to do its job at all. This just makes CLAUDE.md say so.
