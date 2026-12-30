# 0065. A chromatic step has one numeral, the same in every key

**Status:** Accepted
**Date:** 2026-12-29

## Context

ADR-0059 named a chromatic root from whichever neighbouring degree spelled with fewer
accidentals, flats on a tie. That suits chord names (B, not Cb), but it made the numeral
depend on the key's spelling: the same step was bVII in C and #VI in Db (B major),
and F#m in A minor was "Gbm", bvii. Comparing with the Rock Corpus (ADR-0064) showed it.

## Decision

Decided with the user on 2026-12-29:

- **The numeral comes from a table,** one per mode (`_CHROMATIC` in
  `engine/theory/numerals.py`):

  | Key | Chromatic steps |
  |---|---|
  | Major | bII, bIII, bV, bVI, bVII |
  | Minor | bII, #III, bV, #VI, and #VII as before |

  Minor's 3rd and 6th are raised because musicians treat them so: the melodic minor scale
  raises the 6th, and the major chord on the 3rd borrows from the parallel major.
- **A root is spelled as its numeral's degree,** unless its other neighbour takes fewer
  accidentals: F#m in A minor, and still B, not Cb, in Db major.
- **Unchanged:** diminished chords raise the degree below (#i°7), applied chords, and
  counting minor keys from natural minor (III, VI, VII, where the corpus writes bIII, bVI,
  bVII).

This replaces ADR-0059's rule for chromatic roots.

## Results

| | Before | Now |
|---|---|---|
| Same numeral as the Rock Corpus's authors, chords off the key's scale | 3,096 of 3,395 (91.2%) | 3,378 (99.5%) |
| Same chord name as the Beatles, Queen and Carole King annotators, chromatic roots | 1,025 of 1,120 | 1,025 |

The 17 numerals that still differ are all bV, where the authors wrote #IV.

## Known limits

- No annotated song has a chord whose name the minor-key change affects, so F#m over Gbm
  in A minor rests on theory, not on that check.
- #IV or bV is close to even: the authors wrote bV 32 times and #IV 17.

## Alternatives considered

Scored before building (numerals / names):

- **#IV instead of bV** (99.1% / 1,026).
- **Flats everywhere, in minor too** (98.6% / 1,025): F#m in A minor stays Gbm.
