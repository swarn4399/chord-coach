# 0062. The theory panel: a Theory switch, a pattern lane and an explanation card

**Status:** Accepted
**Date:** 2026-12-29

## Context

Task 5.5 brings the named progressions (ADR-0060) and their explanations (ADR-0061) to the
page. Some players want the theory; others only want the chords and the practice tools.

## Decision

Decided with the user on 2026-12-29:

- **Patterns in the contract** (v6 -> v7): `Pattern {name, start_time, end_time, numerals,
  repeats, why_it_works, listen_for}` and `Analysis.patterns`. Derived from the Simple
  view's chords and the keys, like the numerals: on analysis, on opening (after fixes) and
  when a recording stops; never stored, and empty on a live chart. One function,
  `explained_patterns` in `engine/theory`, matches and explains. The key isn't in a
  `Pattern`: the page has the key stretches.
- **A "Theory" switch** beside Simple / Detailed, off at first and remembered in the
  browser. It shows or hides the numerals, the pattern lane and the card. The key,
  sections, loops, speed, chord fixing and key-aware spelling are always there. This
  replaces ADR-0059's numerals "always on". It is separate from Simple / Detailed, which
  is about how many chords to show. There is no switch on a chart without keys.
- **A pattern lane** between the sections and the chords, in both views, marked like the
  sections when playing or in the loop. A mark has the pattern's name, and "×2" when it is
  played twice in a row. When two patterns share a chord, the later is drawn on top. No
  lane without patterns, or when nothing can be looped.
- **Clicking a mark** loops the pattern, jumps to its start and opens a card under the loop
  buttons, where *Fix chord* opens too. The card puts "listen for" before "why it works",
  since the pattern may already be playing. The page scrolls only as far as needed to show
  it.
- **The card closes** with Close or by turning Theory off (the loop stays), when something
  else is looped or the loop is cleared, and when a fix leaves no such pattern.

## Known limits

- A pattern is only as right as its chords and key (ADR-0058, ADR-0060).
- A song can have no named pattern; the page then shows no lane and doesn't say why.
- The names used on the page ("Four-chord loop") are kept there, apart from the engine's.

## Alternatives considered

- **Beginner and Advanced modes:** they ask people to rate themselves and bundle unrelated
  things; a beginner may want the plain-English explanations most.
- **Explaining whatever is playing:** the text would change before it could be read.
- **A list of the song's patterns:** a good overview, but apart from the chords it
  describes. It could be added later.
- **A pop-up, a tooltip or a side panel for the text:** they cover the chords, vanish when
  the mouse moves, or narrow the timeline.
- **Fetching each text on click:** a route, a loading state and an error state for a few
  hundred characters.
- **A "copy question" button** for a progression with no name, to paste into claude.ai
  (planned in ADR-0061): dropped from 5.5 and left as an idea for 5.4b.

## Consequences

- A stale server shows the restart line (contract v7).
- Part of Slice 6's beginner split is done: theory is hidden until asked for.
