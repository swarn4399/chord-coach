# 0009. Model abstraction: `ChordModel` interface, Chordino baseline, mir_eval harness

**Status:** Accepted
**Date:** 2026-12-09

## Context

BTC fine-tuning is an explicit future milestone (§5 of the roadmap), and there needs
to be a way to tell whether BTC is actually better than a classical method on this
specific audio.

## Decision

BTC runs behind a `ChordModel` protocol with a registry. Chordino is a second
implementation used as a comparison baseline. Both are scored by the same `mir_eval`
harness against the same annotated songs.

## Alternatives considered

- Hard-code BTC calls throughout the analysis pipeline — blocks swapping in a
  fine-tuned model later.
- Skip a baseline model entirely — no sanity check on whether BTC is worth its
  complexity here.

## Consequences

The "BTC fine-tune" future milestone becomes additive: register a new model, no
changes to `analysis`/`theory`/`server`.
