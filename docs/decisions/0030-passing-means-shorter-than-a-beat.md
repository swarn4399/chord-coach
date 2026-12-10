# 0030. A passing chord is one shorter than a beat (replaces ADR-0025's start rule)

**Status:** Accepted
**Date:** 2026-12-10

## Context

ADR-0025 called a `ChordEvent` "passing" if it didn't start within 50 ms of a tracked
beat. The 1.3 test used synthetic frames with perfect timing, so it passed. The first
real songs through the task 1.7 CLI showed the rule doesn't survive real data. On the 10
eval songs it flagged **64-88%** of BTC's chords as passing, and Simple view (ADR-0026)
then deleted them. Let It Be's Simple chart lost most of its changes.

Measured on those songs:

- **BTC's change times are only accurate to about ±0.1 s** (93 ms frames), so a 50 ms
  window mostly measures jitter. Even against Isophonics' hand-annotated beats, 50-95%
  of BTC's changes missed it, including on Michelle, where the tracker's beats match
  the annotation almost perfectly (F-measure 0.99).
- **The beat tracker sometimes doubles the tempo** (Let It Be and Something came out
  at 2x) or lands off the beat. Relative to the tracked beats, Let It Be's chord
  changes fell at uniformly random phases.
- **Chord length is robust:** main chords last 1-4 s and passing chords about 0.3-0.8 s,
  so ±0.1 s barely matters. Flagging chords shorter than one beat marks 1-36% per song.

## Decision

Agreed with the user on 2026-12-10: **a `ChordEvent` is passing iff it lasts less than
one beat period**, where the beat period is the median gap between tracked beats. With
fewer than two beats there is no period, and nothing is passing. `segment()` loses its
`beat_alignment_tolerance_s` parameter.

The rest of ADR-0025 stands: no `ChordEvent` for `N`/`X`, and confidence is the
run's mean.

## Alternatives considered

- Keep the start rule with a 150 ms window: still flags about 20% on Let It Be, because
  beat-tracking errors move the grid itself.
- Short *and* off-beat (150 ms): flags the fewest chords, but two rules to explain and
  test, and it still depends on the timing BTC is worst at.

## Consequences

- **The rule fails toward the safe side.** Calling a main chord "passing" deletes it
  from Simple, so the learner plays the wrong chord. Calling a passing chord "main"
  only leaves one extra short chord on the chart. A doubled tempo halves the threshold,
  so fewer chords get flagged.
- **BTC's brief quality flicker (F -> Fmaj7 -> F) counts as passing.** Simple hides it,
  which is welcome cleanup, but Detailed marks it "(passing)" when it's really noise.
- **Length can't tell a true passing chord from a short ordinary one** in a fast-changing
  song. That needs harmony (does the bass walk between its neighbours?), which belongs
  to Slice 5's theory layer, as ADR-0006 already anticipates.
- Beats now only decide `is_passing` through their period, so beat-tracker phase errors
  no longer matter. Tempo-doubling errors still do.
