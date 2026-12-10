# 0017. CI re-runs pre-commit hooks as a secrets/large-file backstop

**Status:** Accepted
**Date:** 2026-12-09

## Context

The approved CI spec (roadmap §1) was `make check` only. `git commit --no-verify`
bypasses pre-commit entirely, which would let a secret or an audio file slip past
gitleaks and the large-file guard with nothing downstream to catch it — and
[CLAUDE.md](../../CLAUDE.md)'s don'ts treat "no secrets outside `.env`" as a hard
rule, not a best effort. This was flagged to the user as a deviation from the
approved CI spec before implementing it.

## Decision

Add a final `pre-commit run --all-files` step to `.github/workflows/ci.yml`, after
`make check`.

## Alternatives considered

- Keep CI to exactly `make check`, trusting CLAUDE.md's "never skip hooks" rule and
  pre-commit alone — rejected: a leaked secret can't be un-leaked once it reaches
  GitHub, so the one rule worth a redundant check is this one.

## Consequences

Costs ~20s per CI run. A skipped local hook now fails the build loudly on push
instead of landing on `main` silently.
