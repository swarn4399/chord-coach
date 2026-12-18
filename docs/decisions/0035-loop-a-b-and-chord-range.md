# 0035. Looping: A–B snapped to chord changes, and "section" as a chord range for now

**Status:** Accepted; "no click-to-seek" for loop clicks is superseded by [0046](0046-section-lane.md)
**Date:** 2026-12-13

## Context

Task 2.4 asked for looping by A–B points and by section, gated by component tests and a
🎧 check at 75% speed. Automatic section detection (verse/chorus) is task 3.4 in
Slice 3, so there were no sections to loop yet. How to set A and B, and how to make
playback actually loop, also needed deciding.

## Decision

Decided with the user on 2026-12-13:

- **"Section" means a range of chords until task 3.4.** Click a chord block on the
  timeline to loop that chord; shift-click another block to extend the loop to it, in
  either direction. The loop spans exactly from the first chord's start to the last
  chord's end. Detected sections can later feed the same `Loop` shape.
- **"Set A" / "Set B" buttons capture the playback position, snapped to the nearest
  chord change**, so a loop starts and ends on a chord change. "Set B" stays disabled
  until A is set, and "Clear loop" removes the loop.

Implementation choices:

- Pure logic lives in `web/src/player/loop.ts` (`snapToChordBoundary`, `loopFromAB`,
  `loopFromChords`, `loopRestart`) and is table-tested. The components only wire it up.
- **The loop restarts on the first animation frame at or past the loop end**, in the
  same frame loop that already reports the position (ADR-0033). It can overshoot by
  about one frame (~16 ms).
- Timeline chord blocks became `<button>`s: clickable and keyboard-reachable. Clicking
  now picks a loop range; there is still no click-to-seek.
- Loading a new file clears the loop.
- A one-line hint under the loop buttons explains both ways to make a loop. It was
  added at the user's request after their 🎧 check, because nothing else revealed
  shift-click.

## Alternatives considered

- Leaving the section loop until 3.4: the gate would cover A–B only.
- A and B at exact times: more control, but loops could cut a chord in half.
- Scheduling the restart precisely with the Web Audio API: more accurate than one frame,
  but it means replacing the `<audio>` element. Not needed unless the 🎧 check hears a
  glitch.

## Consequences

- When 3.4 lands, "section" can mean a detected verse or chorus, through the same loop.
- There's no lead-in count before each repeat, and no drag handles to adjust a loop on
  the timeline.
