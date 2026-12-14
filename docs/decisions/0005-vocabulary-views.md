# 0005. Chord vocabulary: BTC large-vocab, Simple/Detailed views

**Status:** Accepted; amended by [0037](0037-simple-view-in-analysis.md) (the Simple view travels in the `Analysis`)
**Date:** 2026-12-09

## Context

BTC's large-vocabulary model recognizes 170 chord classes, including extensions most
players don't need while first learning a song.

## Decision

Use BTC's 170-class output as the source of truth. Expose two UI views: **Simple**
(triads/7ths) by default, **Detailed** (adds extensions and passing chords) as a
toggle.

## Alternatives considered

- A small-vocabulary model only — loses the color chords serious players want in
  Detailed view.
- Always showing the full 170-class output — overwhelming for a first pass at learning
  a song by ear.

## Consequences

Needs a pure, table-tested vocabulary-reduction layer (task 1.4, e.g. Cmaj9 → C,
G7/B → G7) that's independent of which model produced the raw label.
