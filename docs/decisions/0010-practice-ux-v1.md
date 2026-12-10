# 0010. Practice UX for v1: look-ahead, loop, slow-down, Simple/Detailed

**Status:** Accepted
**Date:** 2026-12-09

## Context

Many practice-UX features are plausible (metronome, transposition control,
voice-leading visuals, playlists); v1 needs a bounded set.

## Decision

v1 ships exactly four practice features: a look-ahead chart, A–B/section looping,
slow-down with pitch preserved, and a Simple/Detailed toggle.

## Alternatives considered

Voice-leading visuals, a metronome/click track, a transposition control, and
multi-song playlists were all discussed and **deferred, not rejected** — they didn't
make the v1 cut.

## Consequences

Slice 2 (tasks 2.3–2.6) maps one task per feature, each gated by a component test plus
a 🎧 listening check at 75% speed.
