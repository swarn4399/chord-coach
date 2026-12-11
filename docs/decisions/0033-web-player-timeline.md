# 0033. Web player: horizontal timeline, frame-rate sync, Detailed view, dev proxy

**Status:** Accepted
**Date:** 2026-12-11

## Context

Task 2.2 asked for an audio player with a chord chart synced to playback ("timeline
only"; the look-ahead view is task 2.3). It needed a layout, a way to follow the
playback position closely enough for chord changes, a view (the API returns Detailed
chords, and Simple's reducer is Python-only until task 2.6), and a way for the page to
reach the API.

## Decision

Decided with the user on 2026-12-11:

- **A horizontal strip**: one block per chord, as wide as it lasts (80 px per second),
  labelled with its chord symbol, with a playhead. The current chord is highlighted, and
  when the playhead leaves the visible part the strip scrolls to put it a quarter of the
  way in.
- **Detailed view, with passing chords dimmed.** No server change; Simple arrives with
  task 2.6's toggle.

Implementation choices:

- **The local file plays in the browser** (`<audio controls>` on an object URL) while
  the same file is uploaded to `POST /analyze`, so playback needs no round trip.
- **Position is read every animation frame while playing** (~60/s). The audio element's
  `timeupdate` event fires only ~4 times a second, too coarse to change a highlight on
  time. `chordAt` (binary search; start inclusive, end exclusive) picks the current
  chord. Its table test is the task's gate.
- **`chart/symbol.ts` copies `vocab.chord_symbol`'s tables** into TypeScript. This is a
  deliberate duplication; the two must be kept in step when a quality is added, and the
  TS test uses the same examples as the Python one. An unknown quality displays as
  `C:quality` rather than failing. Generating the table from Python would remove the
  duplication, but it's more machinery than one small table needs.
- **Vite's dev server proxies `/analyze` to the API on `localhost:8000`**, so the page
  stays same-origin and the API needs no CORS setup.

## Alternatives considered

- A vertical list like the CLI's: simplest, but chord lengths aren't visible.
- Simple via `?view=simple` on the API: overlaps with task 2.6's toggle.
- Component tests: they would need a new testing library (e.g. Testing Library with
  jsdom); the gate asks only for the lookup test, plus a 🎧 sync check.

## Consequences

- Running the app takes two processes: `make serve` (API) and `npm --prefix web run dev`.
- There's no seek-by-click, zoom or model picker yet.
- If a second file is picked while the first is still analysing, the first result can
  arrive last and win. Acceptable for a single local user.
