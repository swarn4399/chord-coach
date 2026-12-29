# 0007. Theory pipeline: key → Roman numerals → pattern matcher → cached LLM "why"

**Status:** Accepted; Roman numerals come from our own rules in `engine/theory/numerals.py`, not `music21` (amended by [0059](0059-roman-numerals.md)); the LLM step is postponed to task 5.4b, with fixed texts until then ([0061](0061-fixed-explanations.md))
**Date:** 2026-12-09

## Context

A chord chart alone doesn't explain why a progression works musically, which is part
of what makes practicing with this tool more useful than a plain chord sheet.

## Decision

Key detection → `music21` Roman numeral analysis → a hand-written pattern matcher
(ii–V–I, etc.) → Claude Haiku writes the natural-language "why" for a progression,
cached per progression (not called live per chord).

## Alternatives considered

- Let the LLM derive Roman numerals and name patterns unaided — risks musically wrong
  or inconsistent labels; `music21` and a rule-based matcher are deterministic and
  checkable.
- Call Haiku live on every chord change — slow, costs money per play, and loses the
  caching benefit since progressions repeat within a song and across songs in the same
  key.

## Consequences

The `Explainer` protocol needs a fake implementation for tests (task 5.4), so theory
tests don't depend on a live API call. The cache key is progression + key, not the
song, so explanations are reused across songs.
