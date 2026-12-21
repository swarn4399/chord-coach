# 0054. Click-to-correct, with the model's top 3 as suggestions

**Status:** Accepted
**Date:** 2026-12-21

## Context

Task 4.5 lets the user fix a wrong chord. Three things were open (ADR-0049, ADR-0050):
where the suggestions come from, since frame probabilities aren't stored; what a fix
made in the Simple view means, since a Simple chord can stand for several Detailed ones;
and how the contract's `Correction` (two whole `ChordEvent`s) maps to the `corrections`
table (one span and two labels).

## Decision

Decided with the user on 2026-12-20 and 2026-12-21:

- **Where to fix:** a "Fix chord" button in the loop controls, active when the loop covers
  exactly one chord, which is what clicking a chord does. Otherwise it is greyed out with
  "Click one chord to fix it." There's no fixing while recording, or on an upload opened
  without its file.
- **Suggestions are computed during analysis and stored.** `segment()` keeps each chord's
  three likeliest other labels by mean probability over its frames, skipping no-chord,
  the chosen chord, repeats once a slash bass is dropped, and labels at zero probability.
  This is **contract v4**: `ChordEvent.alternatives`, up to three `ChordAlternative
  {root_pitch_class, quality, probability}`, empty by default. It is also **schema v3**:
  a `chord_alternatives` table, and the library's **first migration**
  (`migrations/2_to_3.sql`, which creates the empty table). Songs saved before it get no
  suggestions, only "Other…". The chords themselves don't change: `make eval` matched
  the baseline exactly.
- **A fix relabels a span of the Detailed chart.** The Simple view and the sections are
  recomputed from the fixed chart, so the two views always agree. A fix made in the
  Simple view uses that chord's whole span and replaces every Detailed chord under it.
  `apply_corrections` (pure, `engine/analysis/corrections.py`) drops the chords inside
  the span and trims any that stick out. A fixed chord has no confidence and no
  suggestions, and it is passing only if every chord it replaced was. The model's chart
  is never overwritten (ADR-0008).
- **Simple-view suggestions** come from the longest Detailed chord under the Simple
  chord, reduced by the Simple rules, without repeats or the Simple chord itself.
- **The server applies fixes; the page only shows them.** `OpenedSong` gains
  `corrections`, and its `analysis` already has them applied. `POST
  /songs/{id}/corrections` with `FixChord {start_time, end_time, root_pitch_class,
  quality}` and `DELETE /songs/{id}/corrections/{correction_id}` both return the updated
  `OpenedSong`. The Simple rules stay in Python only (ADR-0037), and the page has a
  single way to update. There's a 422 for an unknown quality or a span with no chord
  under it, and a 404 for an unknown song or fix.
- **The newest fix wins:** a new fix deletes every stored fix it overlaps, so each chord
  maps to at most one fix. **Undo is per fix**, not a history.
- **Mapping to `Correction`:** both `original` and `corrected` carry the fix's span and
  the fix's id, so a fix reads back exactly as it was returned. The page can then find a
  fixed chord by id. `original` is the model's longest Detailed chord under the span (for
  a Simple-view fix that's the Detailed label, such as G9, not G7), which is what 4.6
  needs to know.
- **"Other…"** is a row of 12 roots and then a row of qualities: the 12 Simple qualities
  in the Simple view, all 22 in the Detailed view. It opens on the chord's own root
  (added on 2026-12-21 after trying it): the model gets the quality wrong more often than
  the root (eval: root 0.873, sevenths 0.787), so a same-root fix is one tap, while
  another root is still one tap away. No slash chords (no model emits a bass,
  ADR-0028), no "no chord", and no typing. The page imports both lists from
  `web/src/api/generated-vocab.ts`, which `make gen-types` writes from `vocab.py`, so
  there's no copy to keep in step.
- **The panel** shows "Fix G (1:02.0 – 1:05.3)", up to 3 suggestions best first as chord
  symbols **without percentages**, "Other…", Cancel, and "Undo fix (was Am7)" on a fixed
  chord. After a fix the loop stays on the span, so the fix can be checked by ear. A fixed
  chord gets a corner dot, with "Fixed by you (was Am7)" on hover.
- **The WebSocket protocol stays at v2.** A live chart carries the new optional
  `alternatives` field, which the page ignores while recording.

## Alternatives considered

- Rerunning the model to get suggestions when the user clicks Fix: slow, and impossible
  for an upload whose file isn't kept.
- Separate fixes per view: a fix in Simple would leave the old chord showing in
  Detailed.
- The page applying fixes itself for instant feedback: it would need its own copy of the
  Simple rules. Returning only the changed chords instead of the whole chart needs merge
  logic on the page.
- For overlaps: layering every fix oldest to newest (undoing a hidden fix changes
  nothing visible), or refusing an overlapping fix until the old one is undone.
- An undo history, a "reset all fixes" button, or holding fixes as a draft until Save.
- Showing the probabilities: BTC spreads them over 170 labels, so a good suggestion
  reads 0.05 to 0.15. On *Let It Be* the runners-up are mostly under 0.1, which looks
  like "probably wrong", and the numbers aren't calibrated.
- All 22 qualities in both views, or a hand-copied Simple list with a drift test.

## Consequences

- `segment()` does more work: 37 ms for *Let It Be*'s 2,626 frames.
- A Simple-view fix over a passing chord replaces it. To keep it, fix in the Detailed
  view.
- Fixes can't split, merge or retime chords: a fix always has the span of a chord on
  screen.
- An overwritten fix is gone for good.
- From now on a schema change ships a migration script, and `test_schema` checks that a
  migrated library matches a new one.
- Probabilities are stored, so they could be shown later, for example in the "Maestro"
  mode noted in TASKS.md, once 4.6 shows how far to trust them.
