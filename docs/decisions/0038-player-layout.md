# 0038. Player layout: a playback row, then one chord panel

**Status:** Accepted
**Date:** 2026-12-13

## Context

By the end of task 2.6, every control sat in its own row under the audio bar: speed,
Simple/Detailed and the loop buttons, then the look-ahead and the timeline. After using
it, the user raised the layout, which became task 2.7.

## Decision

Decided with the user on 2026-12-13, by grouping controls by what they act on:

- **Playback row:** the audio bar with the speed buttons beside it. On a narrow window
  the speed buttons wrap below the bar.
- **Chord panel**, one bordered block, from top to bottom:
  - Simple/Detailed at its top right, because it changes what the panel shows;
  - the look-ahead directly above the timeline, so the two chord displays sit together
    (the user's point);
  - the loop buttons and hint under the timeline, next to the blocks you click and
    shift-click to make a loop.

Implementation choices:

- Only `App.tsx`'s structure and `index.css` changed; the controls themselves are as
  they were.
- `App.test.tsx` loads a song (mocked `fetch`) and checks which row each control is in
  and the order of the chord panel.

## Alternatives considered

- Simple/Detailed on the playback row: tidy, but it doesn't change playback.
- Loop buttons between the playback row and the look-ahead: this would split them from
  the timeline they act on.

## Consequences

- In a very short window, the loop row can fall below the visible area.
