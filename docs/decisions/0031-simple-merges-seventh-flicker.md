# 0031. Simple merges same-root 7th flicker into the triad; Simple's cutoff stays one beat

**Status:** Accepted
**Date:** 2026-12-10

## Context

The task 1.7 listening check on a song in F minor found Simple view (ADR-0026) splitting
held chords into rapid changes. 14 of its 104 Simple chord changes kept the root and only
switched quality: Fm <-> Fm7 (9), A# <-> A#7 (3), A#m <-> A#m7 (2). BTC is unsure
whether a 7th is present, and since Simple keeps 7ths, each flip showed as a chord
change. The user also asked for playability: hold the main triads rather than chase
flicker.

The same song kept a few 0.6-0.8 s chords in Simple because the beat tracker read it at
double tempo (136 bpm), halving ADR-0030's one-beat cutoff.

## Decision

Agreed with the user on 2026-12-10:

- **In Simple, touching same-root chords that differ only by a 7th merge into one chord
  labelled with the triad** (Fm + Fm7 -> Fm, A# + A#7 -> A#, Bm7b5 + Bdim -> Bdim).
  "Same triad" is `vocab._TRIAD`: maj/7/maj7 -> maj, min/min7/minmaj7 -> min,
  dim/dim7/hdim7 -> dim. A 7th that is held on its own, not flickering with its triad,
  still shows (G7 stays G7). Same root with a different triad (C -> Cm) does not merge.
  Detailed is unchanged.
- **Simple's passing cutoff stays at one beat; no absolute floor (such as 1 s) is
  added.** In the 10 annotated Beatles songs, 18% of real chords last under 1 s (39% in
  A Hard Day's Night, 35% in Something). A floor would delete real main chords from
  Simple, the harmful failure ADR-0030 avoids. Tempo doubling should be fixed at its
  source (beat tracking, measurable against Isophonics' annotated beats), not hidden by
  a cutoff.

## Alternatives considered

- Simple = triads only, reversing ADR-0026's "keep all 7ths": removes all 7th flicker,
  but also hides 7ths that are really held.
- Leaving it for the Simple/Detailed toggle (task 2.6): the flicker already made the CLI
  chart harder to play from.

## Consequences

- On the F-minor song, Simple went from 105 to 91 chords with no same-root flicker left;
  for example, Fm / Fm7 / Fm from 1:37 became one Fm held to 2:03.
- A flicker run is labelled with the triad even if the 7th covered most of it. The 7th
  is still visible in Detailed.
- Tempo doubling remains a known beat-tracking weakness (ADR-0030); a future task can
  measure and fix it.
