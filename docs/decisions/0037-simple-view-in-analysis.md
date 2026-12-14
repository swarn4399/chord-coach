# 0037. Simple/Detailed toggle: both views in one Analysis, opening in Simple

**Status:** Accepted
**Date:** 2026-12-13

## Context

Task 2.6 asked for a Simple/Detailed toggle in the web app, gated by component tests and
a 🎧 check at 75% speed. The Simple view's rules live in the Python engine's
`simplify()` (ADR-0026, ADR-0031), but `/analyze` returned only the Detailed chords.
ADR-0005 and the `Analysis` docstring had said the toggle would be a display-time
reduction, not stored data.

## Decision

Decided with the user on 2026-12-13:

- **`Analysis` gains `simple_chord_events`, which is `simplify(chord_events)`.** The
  server fills it in, so toggling is instant and the reduction rules stay in Python
  only. This is a contract change: `CONTRACTS_SCHEMA_VERSION` goes from 1 to 2, and the
  generated TypeScript types and fixtures are regenerated.
- **A song opens in the Simple view.** Detailed is one click away, and the view you
  chose stays when you load another song.

Implementation choices:

- The field is derived data. Once Analyses are stored (Slice 4), it should be
  recomputed from `chord_events` rather than stored.
- The look-ahead, timeline, loop buttons and chord-range loops all use the chosen view's
  chords. A loop is a pair of times, so it survives a toggle.
- The timeline is re-created on each toggle, so a chord clicked in one view can't be
  extended by a shift-click in the other, where the same position means a different
  chord.

## Alternatives considered

- A separate `POST /simplify` endpoint: no contract change, but the first toggle waits
  on a request.
- Porting `simplify()` to TypeScript: instant, but the same rules in two languages
  would drift apart.

## Consequences

- This amends ADR-0005: the toggle still switches between two views of one model run,
  but the Simple view now travels in the API response instead of being computed in the
  browser.
- The CLI is unchanged; it already has `--detailed`.
