# 0013. Working mode: Claude implements, the user judges by ear

**Status:** Accepted
**Date:** 2026-12-09

## Context

Musical/audio correctness ("does this chord chart actually sound right") isn't
something a line-by-line code review catches, and isn't something Claude should
self-certify either.

## Decision

Claude implements each task. The user reviews the code and separately judges the
musical/audio output by ear — the 🎧 gates in the task list — rather than reviewing DSP
internals line by line. Expected pace is roughly 5–10 hours/week of the user's
attention.

## Alternatives considered

- Pair-program every line — not practical at this pace.
- Let Claude self-grade audio quality — rejected; musical correctness is the one thing
  that has to stay a human judgment call.

## Consequences

Every task that touches audio output or chord correctness carries an explicit 🎧 gate
in `docs/TASKS.md` that only the user can close.
