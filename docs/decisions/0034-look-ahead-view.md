# 0034. Look-ahead view: current + next three chords, countdown in seconds

**Status:** Accepted
**Date:** 2026-12-13

## Context

Task 2.3 asked for a look-ahead view with a countdown, gated by component tests and a
🎧 check at 75% speed. The API returns chord events but no beat times, and the web app
had no way to test React components.

## Decision

Decided with the user on 2026-12-13:

- **Show the current chord large, the next three chords beside it, and a countdown in
  seconds to the next change** ("F in 1.4 s"), above the timeline. A gap shows "—", and
  the countdown disappears after the last change. Passing chords are dimmed in the
  upcoming list, as on the timeline.
- **Seconds, not beats.** A beat countdown needs beat times in `Analysis`, which would be
  a contract change. Seconds work with the events the API already returns.
- **Component tests use `@testing-library/react` with `jsdom`** (plus
  `@testing-library/dom`, which the React library needs alongside it in its current
  version), all as dev dependencies. jsdom is switched on per test file
  (`// @vitest-environment jsdom`), so the other tests keep running in plain Node.

Implementation choices:

- The logic is a pure function, `lookAhead()` in `web/src/chart/upcoming.ts`. It shares
  `lookup.ts`'s binary search, now `lastStartingAtOrBefore()`, with `chordAt()`. The
  component `LookAhead.tsx` only renders. The logic file isn't named `lookahead.ts`
  because on Windows that would be the same file name as `LookAhead.tsx`.

## Alternatives considered

- A beat countdown: needs beat times in the `Analysis` contract.
- happy-dom instead of jsdom: lighter, but less complete.

## Consequences

- The 🎧 check at 75% speed can use the browser's built-in playback-speed menu until
  task 2.5 adds a proper slow-down control.
- If BTC's quality flicker shows up in the Detailed view, the countdown resets for each
  short chord. The Simple toggle (2.6) is expected to calm this.
