# 0001. Product scope: a personal learn-by-ear practice tool

**Status:** Accepted
**Date:** 2026-12-09

## Context

The original brain dump covered three unrelated ideas: a survey of AI music tools, live
chord recognition, and fine-tuning an LLM on ABC notation. A grilling session with the
user narrowed this to one product before any code was written.

## Decision

Build a personal practice tool for **learning songs by ear at the keyboard**. A song
plays on any speaker; the tool listens through the mic and builds a play-along chord
chart with passing chords and theory labels explaining *why* the transitions sound
good. The user picks up the melody themselves — the tool's job is chords and
transitions only. It starts as a personal tool and later becomes a showcase project.

## Alternatives considered

- A survey/comparison piece on existing AI music tools — not a product, dropped.
- A standalone live chord-recognition app with no theory layer — loses the "why" that
  makes the tool useful for practicing, not just transcribing.
- Fine-tuning an LLM on ABC notation as the core deliverable — kept as a possible
  future milestone (§5 of the roadmap), not the v1 product.

## Consequences

Every downstream scope decision (vocabulary, theory layer, practice UX) serves this one
use case. Melody detection, lyrics and full transcription are explicitly out of scope
for v1.
