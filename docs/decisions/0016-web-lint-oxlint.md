# 0016. Web lint tooling: oxlint instead of eslint

**Status:** Accepted
**Date:** 2026-12-09

## Context

[0015](0015-tooling-extras.md) and the original roadmap's CLAUDE.md draft specified
"TS strict, eslint" for the web half. When task 0.1 actually ran
`npm create vite@latest -- --template react-ts`, the template's default had changed:
it now scaffolds **oxlint**, not eslint. This surfaced mid-task and was decided with
the user rather than silently substituted.

## Decision

Keep oxlint. Gate it with `--deny-warnings`, since oxlint's default CLI exit code
ignores warning-level violations, which would have made `lint` a silent no-op in
`make check`.

## Alternatives considered

- Switch to eslint + typescript-eslint, matching the original roadmap text exactly —
  gains type-aware lint rules (e.g. flagging floating promises), which matters most
  for the WebSocket/AudioWorklet code arriving in Slice 3. Costs ~8 more dev
  dependencies, a flat config file, and noticeably slower lint runs.
- Run both (oxlint for speed locally, eslint for type-aware rules in CI) —
  rejected as premature: two linters that can disagree is standing maintenance tax
  against a bug class (unhandled promises) that doesn't exist in the code yet.

## Consequences

`tsc --strict` is left covering the type-checking half; oxlint does not currently
have type-aware rules. Revisit narrowly — add `typescript-eslint` scoped to its
async/promise rule set, not a parallel general-purpose linter — if Slice 3's
WebSocket/AudioWorklet code actually produces a bug oxlint misses.
