# 0004. Progressive analysis: re-analyze every ~5 s, full pass on stop

**Status:** Accepted
**Date:** 2026-12-09

## Context

Live mic capture needs to show *something* on screen before the recording ends, but
analyzing frame-by-frame in real time doesn't have enough context for good beat
tracking or chord segmentation.

## Decision

Re-analyze the growing audio buffer roughly every 5 seconds while recording; run one
full high-quality pass when the user stops. The chart stabilizes over time rather than
flickering chord-by-chord.

## Alternatives considered

- Frame-by-frame streaming decisions — too jittery, no look-ahead for beat tracking.
- Analyze only at the end — no live feedback during practice, defeats the point of mic
  capture.

## Consequences

Needs a scheduler component (task 3.3) and a "chart stabilization" test: already-shown
chords flip less than N times on a replayed recording.
