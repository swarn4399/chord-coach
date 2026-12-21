# 0055. Fixes feed a report on disagreements, not the accuracy eval

**Status:** Accepted
**Date:** 2026-12-21

## Context

Task 4.6 was "corrections feed back into the eval set". `make eval` scores a model
against annotations that give the right chord for every moment of a song. A fix (ADR-0054)
says less: "here the user heard something else". It says nothing about the chords the
user left alone, which might have been checked and found right, or never looked at.

The user also raised that a fix is only as good as whoever makes it. A beginner can
mishear (Am and C6 share three notes), a player may prefer a simpler voicing than the
recording, and a quick fix may be "close enough".

## Decision

Decided with the user on 2026-12-21:

- **Fixes feed a report, not a score.** `make eval-corrections` (`eval/corrections.py`)
  reads the library in `data/`, read-only, and prints:
  1. an overview: how many fixes, in how many of the saved songs, and their share of the
     chords' playing time;
  2. whether each fix changed only the quality, only the root, or both;
  3. the 10 most common swaps (`G7 -> G`), and the same by quality for fixes that kept
     the root (`maj7 -> maj`);
  4. how often the fix was the model's suggestion #1, #2 or #3, or came from "Other…",
     over the fixes whose chord had suggestions (songs saved since 4.5).
- **Framed as disagreement.** The report opens with *"Where you disagreed with the model.
  These are your fixes, not checked answers."* It never gates, and nothing feeds back
  automatically: fixes don't retrain the model or move `make eval`'s baseline, and the
  Isophonics annotations stay the only ground truth. A wrong fix can mislead the report,
  never the model.
- **The suggestion a fix took is worked out, not stored.** It's the model chord's
  suggestion #k if the fix matches it, or matches its Simple form for a fix made in the
  Simple view. Otherwise it came from "Other…". The model chord is the longest one under
  the fix, as for the fix's `original` (ADR-0054). A chord picked through "Other…" that
  was also a suggestion counts as that suggestion.
- **A terminal command, not a page.** The report helps decide what to improve, like
  `make eval`, and you're the only user. `Library.song_fixes()` gives each saved song's
  model chart (before fixes) and its fixes. `LIBRARY_FOLDER` moved from the server to
  `engine/library/repo.py`, so the report finds `data/` without importing the server.
- **Plain ASCII output** (`->`, `Other...`): Windows terminals' default encoding can't
  print `→` or `…`, and the first try crashed on them.

## Alternatives considered

- **Checked songs as an answer key:** the user marks a song checked all the way through,
  and `make eval` scores the model on it too. That gives real scores on the user's own
  music, but costs 15–30 minutes a song by ear, needs several songs before the numbers
  mean anything, and turns any wrong fix into a confident wrong score. It's worth
  reconsidering if the report shows the model doing badly on the user's kind of music.
- **Skipping 4.6** until there are more fixes.
- **Recording which suggestion was picked, and in which view,** with each fix: exact, but
  schema v4, a second migration and a `FixChord` contract change, only for bookkeeping
  the report can work out itself.
- **The report as a page in the app:** about three times the work (a route, a contract
  type, a component), and it would show model diagnostics to every user. If wanted
  later, it fits the "Maestro" mode noted in TASKS.md, on top of the same counting code.

## Consequences

- The report reflects whoever made the fixes. If others use the app one day, beginners'
  fixes would be the least reliable: a reason to tie fixing, or this report, to Maestro
  mode.
- Fixes made before 4.5's suggestions existed count in sections 1–3 but not in 4.
- No contract, schema or protocol change.
