# 0059. Roman numerals and key-aware spelling, from our own rules, per chord

**Status:** Accepted
**Date:** 2026-12-24

**Note (2026-12-29):** the numerals are no longer always on: they show when the page's
Theory switch is on (ADR-0062), which overrides the toggle rejected below. A chromatic
root's numeral now comes from a table, not from the fewer accidentals (ADR-0065).

## Context

Task 5.2 labels each chord with its Roman numeral against the key stretch it falls in
(ADR-0057, ADR-0058), and spells chord roots from the key (Db, Eb and Bbm in F minor,
not C#, D# and A#m), raised in the 1.7 listening check. ADR-0007 planned "`music21`
Roman numeral analysis". Every chord already has a root, a quality from the 22 in the
vocab and a key stretch.

## Decision

Decided with the user on 2026-12-24:

- **Our own module, `engine/theory/numerals.py`, not music21** (amending ADR-0007 on
  this point). Given a chord's root, quality and key, the numeral follows from fixed
  rules; music21 would apply the same rules through an adapter around a large library,
  and couldn't fix a wrong chord or key either. Our tables are readable and tested line
  by line, in `theory`, with no new dependency.
- **The conventions:**
  - Case shows the triad (upper: major, augmented, dominant, suspended; lower: minor,
    diminished); the suffix shows only the seventh (7, maj7, ø7, °7, ° and + on
    triads, sus). Extensions are in the chord name above: G13 is V7, C6 is I (a "6"
    after a numeral reads as first inversion).
  - No inversion figures: the slash chord name shows the bass, BTC's least reliable
    output.
  - Minor keys count from natural minor; the raised leading tone counts as diatonic,
    so E7 in A minor is V7 and G#dim7 vii°7 (but B major in C minor is #VII).
  - A chromatic root is named from a neighbouring degree: a diminished-family chord, a
    leading-tone chord, raises the degree below (C#dim7 in C is #i°7, spelled C#); any
    other chord lowers the degree above or raises the one below, whichever spells with
    fewer accidentals, flats on a tie (Db major in C is bII, B in Bb is #I rather than
    Cb, Gb in C is bV).
  - **Applied chords** name what the next chord confirms. A chord is chromatic if any
    of its notes is off the scale (so C7 -> F is V7/IV, while C -> F stays I -> IV). A
    chromatic major or dominant chord whose root is a 5th above the next chord's root
    is V/x; a chromatic diminished-family chord a semitone below it is vii°/x; x is the
    next root's scale degree, by its own diatonic numeral, when it isn't the tonic or
    a diminished triad. Going by the next root's degree, not the next chord, reads
    chains: E7 A7 D7 G7 C is V7/vi V7/ii V7/V V7 I. Without that resolution a chromatic
    chord keeps its plain name (D -> C is II -> I).
  - Each view is labelled on its own: the next chord can differ between Detailed and
    Simple, so a chord can read V7/V in one and II7 in the other.
- **Spelling comes from the same step:** the degree a root is named from fixes its
  letter. Keys are spelled with the fewer accidentals; F# major and D# minor on the
  6-6 ties.
- **Checked against human spellings** (2026-12-25, a one-off script, not kept): on the
  1,371 chords on chromatic roots in the Beatles, Queen and Carole King annotations, in
  their annotated keys, the rule above agrees with the annotators' spelling on 1,225; the
  harmonic chromatic scale (b2 b3 #4 b6 b7), tried during the build, on 1,179. That
  scale writes Cb, Fb and E# where the annotators wrote B, E and F. The one real doubt is
  the tritone when both spellings take one accidental (Eb or D# in A), where the
  annotators split: sharps in 8 songs (51 chords), flats in 3 (49). Yellow Submarine,
  whose annotated key is wrong (ADR-0057), gives 32 of those sharp chords; without it
  flats lead by chords (49 to 19) and sharps by songs (7 to 3). That is no case against
  the flat tie-break, so it stands.
- **Per-chord labels in the contract, worked out in Python** (contract v5 -> v6):
  `ChordLabel {root_name, numeral}`, and `Analysis.chord_labels` and
  `simple_chord_labels`, one per chord of each view in order (a validator checks the
  lengths). Derived like `keys`: on analysis, on opening (after fixes) and when a
  recording stops, never stored; empty on a live chart. A label depends on the chord's
  quality and the next chord, so a per-key lookup couldn't spell C#dim7 and Db in C
  both right.
- **`KeyStretch.root_names`:** each pitch class's usual spelling in the key, for the
  chords the page names that aren't in the chart: the fix panel's suggestions and its
  Other... roots. Key names come from it too ("Db major").
- **The page** shows each numeral as a second line under the chord name in the
  timeline and the look-ahead, always on, cut off with an ellipsis when too narrow (so
  "vii°7/ii" never shows as a different numeral, "vii°7"). The look-ahead marks a key
  change before the first chord in a new key, as the timeline does. Rejected: a toggle
  (a setting nobody asked for), numerals only in the look-ahead, on hover (no hovering
  while playing), a separate lane.

## Known limits

- A numeral is only as right as its chord (BTC) and its key (80% of scored time exactly
  right, ADR-0058): a wrong key mislabels a whole stretch, consistently. Mixolydian songs
  heard a fifth off read their bVII as IV.
- The fix panel's suggestions use the key's usual spelling, so a diminished runner-up
  on a chromatic root shows as, say, Dbdim7 rather than C#dim7. Labelling every
  alternative would be a lot more contract for a rare case in a panel opened now and
  then.
- The CLI (`chord-coach analyze`) and the corrections report keep sharps: they don't
  detect keys. So does a live chart while recording, until the recording stops.

## Alternatives considered

- **music21:** see above.
- **Numerals and spelling worked out on the page:** music rules in two languages, and
  only the Python side checked by the pattern tests; against ADR-0037.
- **A `numeral` field on `ChordEvent`:** that's what gets stored and what a correction
  snapshots; a derived label there would go stale when a key changed.
- **Spelling by a per-key table only:** misspells either Db (bII) or C#dim7 (vii°7/ii).
- **Always plain names, no V/x:** hides the commonest chromatic chord in pop.
- **Inversion figures (V6, V65):** rest on the least reliable part of BTC's output.

## Consequences

- A stale server shows 4.7's restart line (contract v6).
- The sample chart the contract fixtures are made from had a chord quality `"dom7"`,
  which the label parser accepts but the server never sends; the labeller is the first
  code to read it, so the sample now says `"7"`, as the server would.
- Task 5.3's pattern matcher reads these numerals.
- Slice 6 notes measuring the labelling against the Rock Corpus (de Clercq and
  Temperley's Roman-numeral analyses), once its licence and format are checked.
