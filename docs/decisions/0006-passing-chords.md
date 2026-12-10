# 0006. Transitions: sub-beat passing chords, no voice-leading visuals in v1

**Status:** Accepted
**Date:** 2026-12-09

## Context

Passing and approach chords often fall between beats, and voice-leading diagrams are a
materially bigger feature than the rest of v1.

## Decision

Detect passing/approach chords at sub-beat resolution and label them through the
theory layer. No voice-leading visualization in v1.

## Alternatives considered

- Beat-level-only chord resolution — misses the walking-bass/passing-chord detail the
  user explicitly wants to learn by ear.
- Full voice-leading visualization now — deferred as a distinct feature, not dropped.

## Consequences

`segment()` must flag events as "passing" vs. "stable" (task 1.3), and the theory
explainer has to handle sub-beat events, not just one chord per beat.
