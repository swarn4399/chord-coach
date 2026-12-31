# 0066. The page is readable at a glance, easy to hit, and says what it's doing

**Status:** Accepted
**Date:** 2026-12-31

## Context

Task 6.3 reviewed the running page against WCAG 2.2 AA and one moment: the user is at the
keyboard, hands busy, glancing at a screen an arm's length away. The review found 16 things
to fix. These are the ones about seeing and hitting; using the page without a mouse is the
second part.

## Decision

Decided with the user on 2026-12-30 and 2026-12-31, one question at a time:

- **"Your songs" folds to its heading, with the number of songs, while there's a song.** The
  chords sit below the list, so about ten songs pushed them off a laptop screen. It's a
  `<details>`, unfolds with a click or for Rename, and folds again when another song opens.
  The open song's title shows above the player instead.
- **Less fading.** It stacked: a passing chord's numeral was at 2.3:1, and WCAG asks for
  4.5:1. Passing chords fade to 65%, the timeline's numerals not at all; they stay smaller
  and thinner than the names. The current chord is a darker blue. Errors and key changes get
  a lighter colour in dark mode, and a key change's label a patch of page colour, since it
  can sit on any chord.
- **Controls are 32 px, and 44 px where the main pointer is a finger.** The timeline's lanes
  keep their height, so the chords don't move down.
- **On a phone** nothing scrolls sideways but the timeline: a song's title gets its own line,
  and the loop controls and countdown wrap.
- **A section's letter stays at the timeline's edge** while any of the section is in view.
- **The server checks an upload can be read as audio before analysing it.** If not, it
  answers 422 with "Couldn't read notes.txt as audio. Try an MP3 or WAV file." Any other
  failure says something went wrong and that the server window has the details.
- **Recording shows only the time,** counted from the audio received, so it stops if the mic
  does. This replaces ADR-0040's line of samples, rate and chunks.
- **Screen readers hear** the file being analyzed, a recording's start and end, and errors,
  but not each second. Messages sit above the song list, so a long list can't hide them.

## Results

Measured in Edge, light and dark, with 12 saved songs:

| | Before | Now |
|---|---|---|
| Lowest text contrast | 2.3:1 | at least 4.5:1, or 3:1 for large text |
| Page width on a 375 px phone | 543 px | 375 px |
| Smallest button | 21 px | 32 px, or 44 px on touch |

## Known limits

- A very short passing chord in Detailed is narrower than WCAG's 24 px target, as its width
  is its length. Set A and Set B reach the same place.
- Not tried on a real phone or with a real screen reader, so the page isn't claimed to meet
  WCAG as a whole.
- Nothing shows the recording's measured sample rate any more; tests cover the resampler.

## Alternatives considered

- **A scrolling song list, a sidebar, or a page of its own:** always takes room, narrows the
  timeline, or is more than one page needs.
- **Thinner text with no fading:** passing chords look too much like the others.
- **44 px everywhere:** takes room from the chords on a laptop.
- **The page replacing every error 500 with "couldn't read this file":** blames the file when
  the app is broken.
