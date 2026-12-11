# 0026. Simple view: keep all 7ths, drop and merge passing chords

**Status:** Accepted; merging extended by [0031](0031-simple-merges-seventh-flicker.md)
**Date:** 2026-12-10

## Context

Task 1.4 asked for the Simple/Detailed vocabulary reducer (ADR-0005). Three things the
roadmap left open:

- Its gate examples (`Cmaj9 -> C`, `G7/B -> G7`) contradicted ADR-0005's "Simple =
  triads/7ths": one drops the 7th, the other keeps it.
- BTC's large vocabulary has only 14 qualities and no 9ths or slash chords, so neither
  gate example can come out of BTC.
- ADR-0005 says Detailed "adds passing chords", but nothing said what Simple does with
  the time a dropped passing chord occupied.

## Decision

Decided with the user on 2026-12-10:

- **Simple keeps every 7th.** Triads and 7th chords pass through unchanged, an added
  6th reduces to its triad, and a 9th/11th/13th reduces to the 7th chord underneath it
  (`Cmaj9 -> Cmaj7`, `G9 -> G7`, `Am11 -> Am7`). Slash bass is cleared (`G7/B -> G7`).
  The gate's `Cmaj9 -> C` example is superseded by `Cmaj9 -> Cmaj7`.
- **The quality taxonomy is `vocab.QUALITIES` and `vocab.SIMPLE_QUALITY` in
  `engine/analysis/vocab.py`**: BTC's 14 qualities plus the Harte 9th/11th/13th
  shorthands, for later sources such as Chordino and the eval annotations.
  `ChordEvent.quality` stays a `str`, so the contract doesn't change.
- **Simple drops passing chords and merges.** A dropped passing chord's time goes to the
  chord before it, if the two touch. Touching neighbours that reduce to the same chord
  merge into one event with a duration-weighted mean confidence. Events separated by a
  gap ("N") are never stretched or merged across it.
- **Detailed is the segmented `ChordEvent` sequence as-is.** No function needed.

## Alternatives considered

- Keep only the dominant 7th (matches both gate examples literally): rejected by the
  user in favour of ADR-0005's "triads/7ths".
- Triads only: strips more than ADR-0005 asks for.
- Keep passing chords in Simple and only reduce their quality, leaving hiding them to
  the UI (task 2.6): rejected. Simple is meant to be a chart you can strum along to
  without half-beat changes.
- `ChordEvent.quality` as a `Literal`: a contract change (schema version bump plus
  regenerated TS types) that nothing needs yet.

## Consequences

Parsing slash and interval labels such as `G:7/3` is not done yet. It arrives with the
first source that emits them (task 1.5 or 1.6). A quality outside `QUALITIES` makes
`simplify` raise `KeyError` instead of guessing.
