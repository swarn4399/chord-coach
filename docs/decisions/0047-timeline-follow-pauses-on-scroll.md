# 0047. The timeline stops following the playhead for a moment while you scroll it

**Status:** Accepted
**Date:** 2026-12-18

## Context

The timeline follows the playhead: whenever the playhead leaves the first three quarters
of the visible part, the strip scrolls to put it a quarter of the way in. That check runs
on every time update (~60 a second while playing) and couldn't tell the user's scrolling
from playback, so during playback any scroll by hand was pulled straight back. In the
user's 3.4b Chrome check this meant you couldn't look ahead at the chords while a song
played. Nobody had chosen that; it was a side effect.

## Decision

Decided with the user on 2026-12-18 (task 3.4c):

- **Scrolling by hand pauses following.** Any scroll the strip didn't make itself counts
  (wheel, trackpad, touch, scrollbar, keyboard): the strip remembers where it last
  scrolled itself, and a scroll landing anywhere else is the user's.
- **Following comes back** 3 s after the last such scroll (`FOLLOW_PAUSE_MS`, kept as a
  timestamp rather than a timer), or at once on a chord or section click or a seek in the
  player.
- **A seek is a jump of more than 1 s between two time updates** (playback moves ~0.02 s).
  **The loop restarting doesn't count**: a jump landing on the loop's start is the loop's
  own, so scrolling ahead while a short loop repeats isn't undone on every pass.
- **Pressing play doesn't bring following back.** The timeline only sees the time, and
  play doesn't change it; it would take a new "playing" prop from `Player` through `App`
  and `ChordPanel`. It only matters when play comes within 3 s of a scroll while paused,
  and the timer covers that moments later.
- Everything lives in `Timeline`, with the pure checks in `chart/follow.ts`.

## Alternatives considered

- Keep strict following, pausing to look ahead: simple, but fights a natural thing to do
  while practising.
- A "Follow" button to resume: most control, but another control and state to manage.
- Resume only on the timer: a chord click after scrolling would leave the view behind for
  up to 3 s.
- Resume when the playhead comes back into view: natural when looking ahead, but never
  resumes after scrolling back.
- Loop restarts counting as seeks: the view would snap back on every pass of a short loop.

## Consequences

- You can read ahead (or back) during playback; the view catches up on its own.
- A seek landing within 0.05 s of the loop's start is taken for the loop restarting and
  leaves following paused; the timer still brings it back.
- Coming back to a backgrounded tab makes the time jump, which counts as a seek and
  resumes following, which is what you'd want then anyway.
