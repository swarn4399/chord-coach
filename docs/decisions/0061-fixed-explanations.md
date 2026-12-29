# 0061. Fixed explanations of the named progressions; the LLM explainer waits

**Status:** Accepted
**Date:** 2026-12-29

**Note (2026-12-29):** the "copy question" button below was dropped from 5.5 and is kept as
an idea for 5.4b (ADR-0062).

## Context

Task 5.4 was an LLM that writes why a progression works, cached (ADR-0007). API use is
billed separately from the user's Claude Pro plan, which includes no API credits, and the
user wanted to keep the tool free for now. A small model on the laptop (16 GB, no GPU;
ADR-0011) would be slow and the likeliest to get theory wrong.

## Decision

Decided with the user on 2026-12-29:

- **Fixed texts now (5.4), the LLM later (5.4b).** Nothing needs an account, a network or a
  cache yet.
- **11 texts for the nine patterns,** in `engine/theory/explanations.py`: one per distinct
  reason. ii-V-I and the four-chord loop differ between major and minor; the rest have one.
  The loop has no text per starting chord, because the matcher can't tell where a phrase
  starts (ADR-0060).
- **Two parts:** "why it works", two to five short sentences, and "listen for", one thing to
  hear. Written for someone who reads chord names and can find notes on a keyboard.
- **Filled in from the key:** the texts name the key's own chords and notes. They only
  mention roots and plain triads, since the matcher ignores sevenths and the app doesn't
  detect bass notes. Altered notes are spelled from the scale note they alter (F#, not
  Gb, in a D chord in C major), which can differ from 5.2's fewest-accidentals rule.
- **Checked in every key by tests:** wherever a text says a note is in a chord or a half
  step below another, it is.
- **Unnamed progressions** get no explanation. In 5.5 the page offers a "copy question"
  button, to paste into claude.ai.

### Already decided for 5.4b

- It explains any short progression, named or not. Our rules supply the facts; the LLM
  only explains them, and is told not to invent a name.
- It is sent four facts: the key, the Simple view's chord names, their numerals, and the
  pattern name if there is one. Not the song's title or timing: they would split the
  cache, and a title invites half-remembered facts about the song.
- It lives in a new layer, `engine/explain/`, beside `theory`: the only one that may use
  the network, since `theory` is pure.
- Explanations are cached in a new `explanations` table in the library (schema v4), keyed by
  the facts and the model and prompt version, not tied to a song. Only successes are kept.
- Model: Haiku 5.5 on cost, or Opus 5.6 on accuracy, settled by comparing both on about
  five real progressions without knowing which is which.

## Known limits

- In a major key a sus chord alone counts as V (ADR-0060), and a text may then mention a
  leading note the chord doesn't have. It affects 16 of 1,314 matched passes in the 206
  annotated songs and none of 71 on the app's own charts, so it has no wording of its own.
- The same pattern in the same key always reads the same.

## Alternatives considered

- **Haiku now:** cheap, but needs a funded account.
- **A text for each of the matcher's 19 forms:** several would say the same thing.
- **The song's exact chords (Dm9, G13):** repeats of a pattern can use different ones.
