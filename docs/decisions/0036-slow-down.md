# 0036. Slow-down: three preset speeds, pitch kept, countdown in real seconds

**Status:** Accepted
**Date:** 2026-12-13

## Context

Task 2.5 asked for a slow-down control, gated by component tests and a 🎧 check at 75%
speed. Until now the browser's own playback-speed menu stood in for it (ADR-0034).

## Decision

Decided with the user on 2026-12-13:

- **Three preset buttons: 0.5×, 0.75× and 1×.** The current one is pressed
  (`aria-pressed`). The speed starts at 1× and stays when a new song is loaded.
- **Pitch is kept.** The audio element's built-in pitch correction (`preservesPitch`)
  is set on explicitly, so slowed audio stays in the key the chart shows. This needs no
  new dependency.
- **The look-ahead countdown counts real seconds**: song seconds divided by the speed.
  At 0.5×, a change 1.4 s of song away shows "in 2.8 s", which is how long you actually
  wait.

Implementation choices:

- The speed is applied as both `playbackRate` and `defaultPlaybackRate`, because loading
  a new file resets the rate to the default.

## Alternatives considered

- A 50–100% slider, or presets plus a slider: finer control, but fiddlier mid-practice.
- Letting the pitch drop: a cleaner sound at very slow speeds, but the song leaves the
  key you're playing in.
- Pitch-shifting with a Web Audio library: more control over quality, but a new
  dependency with no need for it yet.

## Consequences

- At 0.5× the browser's pitch correction can sound a little "phasey". If the 🎧 check
  finds it bad enough, a better time-stretch library would be a separate decision.
