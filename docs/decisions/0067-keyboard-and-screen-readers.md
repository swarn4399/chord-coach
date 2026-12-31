# 0067. The page works from the keyboard, and Space plays

**Status:** Accepted
**Date:** 2026-12-31

## Context

The second part of task 6.3's review (the first is ADR-0066). Every chord was a Tab stop, 88
in one song, before the loop controls. Closing a panel lost the user's place, and what was
playing or looped showed only as colour. Space, which plays and pauses in most players,
pressed whichever button was clicked last: after Set A, it would set A again.

## Decision

Decided with the user on 2026-12-30, one question at a time:

- **Space plays and pauses, unless the control was reached by keyboard,** which it presses as
  usual. A click or tap means the music, Tab or a strip's arrow keys mean the control. The
  file picker follows the same rule; text boxes and the browser's own player keep Space.
- **Each strip of the timeline is one Tab stop** (a `toolbar`), entered at the item playing
  now. Left, Right, Home and End move inside it, Enter loops, Shift+Enter extends. Moving
  doesn't seek, and holds the timeline for 3 s as scrolling does (ADR-0047).
- **Esc closes the fix panel and the explanation card,** and a focus that was inside goes
  back to the button that opened it. A focus that has moved on isn't taken.
- **Screen readers are told what is playing and what is looped** when the user reaches it,
  not at every chord change.

Implementation choices:

- The page notes the last click or Tab itself. `:focus-visible` can't tell them apart: Edge
  turns it on for a clicked button as soon as a key is pressed.
- The scrolling box is taken out of the Tab order, as Firefox adds it. While the chords
  can't be picked it stays in, so the keyboard can still scroll it.

## Known limits

- Checked in Edge with real key presses. In Firefox, playing, pausing and moving were; that
  Space leaves a clicked button alone wasn't, as headless Firefox presses no buttons by key.
- Not tried with a real screen reader. The explanation card isn't announced when it opens.

## Alternatives considered

- **Space always plays, only Enter presses buttons:** breaks what keyboard and screen reader
  users rely on.
- **Space plays only when no control has the focus:** fails right after a click, when it's
  wanted.
- **A "skip the timeline" link:** the 60th chord still takes 60 presses.
