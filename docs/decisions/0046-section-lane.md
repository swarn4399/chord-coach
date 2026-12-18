# 0046. Section lane on the timeline; clicking a chord or section loops it and jumps there

**Status:** Accepted
**Date:** 2026-12-17

## Context

Task 3.4 put detected sections into every finished `Analysis` (ADR-0045), but nothing on
the page showed them. Task 3.4b draws them and makes them loopable, toward v1's "loop
chorus at 75%". ADR-0035 had made chord-block clicks set the loop, without moving
playback: a loop ahead of the playhead started only when playback reached it.

## Decision

Decided with the user on 2026-12-17:

- **A section lane inside the timeline**, above the chord blocks, on the same scale and
  scrolling with them, so a section lines up with its chords (`SectionLane`).
- **Click a section to loop it; shift-click another to extend the loop across sections**,
  in either direction, the same gesture as chord blocks (`loopFromSections`).
- **Any click that sets a loop jumps to the loop's start**, for chord blocks and sections
  alike. Paused playback stays paused. Set A, Set B and Clear loop don't move playback.
  `App` holds a `seekTo` request (a new object per click, so the same loop picked again
  jumps again) and `Player` applies it. This supersedes ADR-0035's "still no
  click-to-seek" for loop clicks; a click still means "loop this", not "play from here".
- **One colour per letter**, from six muted colours that repeat, with the letter always
  written on the bar. The section under the playhead gets an outline, and sections inside
  the loop get the chord blocks' in-loop marking.
- **No lane without sections**: not while recording, not for a recording kept after a lost
  connection, not for an empty chart. A song with no repeats shows a single "A".
- The time lookup (`spanAt`, renamed from `chordAt`) works on anything with start and end
  times, so chords and sections share it.

## Alternatives considered

- An overview row across the panel's width: shows the whole song's shape at once, but on
  a different scale from the chords. Can be added on top of the lane later.
- A list of section buttons: shows neither the shape nor the chords.
- Section clicks only, or no jumps at all: two similar clicks behaving differently, or
  waiting for playback to reach a loop picked further on.
- Colours without letters: harder for colour-blind users, and nothing to call a section by.
- `Player` jumping on every loop change: Set A/B would jump too, and `Player` would need to
  know which control changed the loop.

## Consequences

- Looping the chorus is one click, and the hint under the loop buttons mentions sections.
- On a long song only the visible part of the lane shows; an overview is a possible later
  addition.
- Six colours repeat, so a song with seven or more different sections reuses a colour; the
  letter still tells them apart.
