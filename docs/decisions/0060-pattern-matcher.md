# 0060. Pattern matcher: nine named progressions, matched on degree and triad

**Status:** Accepted
**Date:** 2026-12-28

## Context

Task 5.3 names common progressions in a song, for the explainer (5.4) and the theory panel
(5.5). ADR-0007 planned "a hand-written pattern matcher (ii–V–I, etc.)" without listing
the patterns, and ADR-0059 expected it to read 5.2's numerals.

## Decision

Decided with the user on 2026-12-28:

- **Nine patterns**, in `engine/theory/patterns.py`:

  | Pattern | Major | Minor |
  |---|---|---|
  | ii-V-I | ii V I | ii V i, ii° V i |
  | II-V-I | II V I | |
  | IV-V-I | IV V I | |
  | V-IV-I | V IV I | |
  | four-chord loop | I V vi IV, from any of its chords | i VI III VII, from any of its chords |
  | doo-wop | I vi IV V, I vi ii V | |
  | Andalusian cadence | | i VII VI V |
  | double plagal | ♭VII IV I | |
  | minor plagal | IV iv I | |

  Chosen partly by counting (a one-off script, not kept): in 206 songs with annotated chords
  and keys (179 Beatles, 20 Queen, 7 Carole King), the first six proposed (without II-V-I,
  IV-V-I and V-IV-I) appeared in 87 songs, all nine in 155.
- **Matched on scale degree and basic triad, not numeral text.** Sevenths and extensions
  are ignored, and an applied numeral can't hide a chord: C7 before F reads V7/IV in C, but
  is still the I of a V-IV-I. Augmented chords count as major, by their third. In
  minor the V must be major. Touching chords with the same root and triad count as one.
- **Sus chords:** one touching a chord on the same root joins it. Alone, it counts as V on
  the fifth degree of a major key, and otherwise matches nothing, having no third to tell
  ii from II, or V from v.
- **What breaks a pattern:** any other chord, any silence, a key change. Allowing any silence
  found 7 more matches on 1,344 in the count, so there is no time limit to tune.
- **Overlaps:** if two matches share two or more chords, the longer is kept; they may
  share one, since a phrase often ends on the chord that starts the next. Passes of the same
  pattern never overlap, the leftmost winning.
- **Repeats:** back-to-back passes with the same numerals are one match with a count. Only
  whole passes count.
- **The Simple view only,** shown in both views by time: its rule for passing chords (shorter
  than a beat) is the only skipping there is.
- **No contract change yet.** A match (`PatternMatch`: name, times, key, numerals, repeats)
  is a dataclass inside `theory`, where 5.4's fixed explanations also live (ADR-0061). Contract types
  change in 5.5, when the page first needs them.

## Checked on real charts

The user's library was empty, so the check ran the pipeline on the 12 songs in
`eval/data/audio` (2026-12-28, a one-off script): 9 had at least one match. On the 10 with
annotations, the app's chords gave 70 passes and the annotators' chords 66, mostly the
same ones. The Simple charts had no silences between chords. Something and Michelle match
nothing with either set of chords.

## Known limits

- A match is only as right as its chords and key: Help! gets one IV-V-I that the
  annotators' chords don't have.
- 12-bar blues isn't named: its bar count defines it, and the matcher doesn't know bars.
- A double plagal running into a four-chord loop (B♭ F C G Am) is dropped for the loop.
- Repeated progressions that aren't on the list get no name; explaining them is for 5.4b
  (ADR-0061).
- The chord a four-chord loop is reported from isn't always where its phrase starts. In
  Let It Be (C G Am F, C G F C, C G Am F ...) most passes are reported from F, the end of
  the phrase before: the leftmost match wins, and the matcher doesn't know phrases.

## Alternatives considered

- **Matching numeral text:** many spellings per pattern, and applied numerals hide chords.
- **Skipping any extra chord:** finds patterns behind a misheard chord, but also names
  ones nobody played.
- **Reporting every overlap:** a doo-wop song would get a second name on every pass.
- **Matching Detailed, or both views:** more matches that rest on the shortest chords, and
  names that change with the view.
- **Contract types now:** nothing would show them until 5.5.
