# 0045. Repeated sections from the Simple chart, carried in `Analysis` (contract v3)

**Status:** Accepted
**Date:** 2026-12-17

## Context

Task 3.4 asks for repeated-section detection, gated by a synthetic AABA test. v1's
definition of done includes "loop chorus at 75%", and ADR-0035 made "section" a clicked
chord range until detected sections could feed the same `Loop`.

## Decision

Decided with the user on 2026-12-17:

- **Scope:** 3.4 is the engine only. The page (a section strip, click to loop) is task
  3.4b.
- **Source:** sections come from the Simple chord chart laid on the beat grid, one chord
  per beat (the chord overlapping the beat most), not from audio similarity.
- **Contract:** a new `Section(label, start_time, end_time)` and a required
  `Analysis.sections`, with `CONTRACTS_SCHEMA_VERSION` 2 -> 3. Like
  `simple_chord_events`, it is derived data, recomputed rather than stored (Slice 4).
- **Matching:** two stretches match if their chords agree beat by beat on at least 85%
  of the beats (`MATCH_FRACTION`), so a misheard chord in a repeat doesn't break it.
- **Which repeat:** among stretches of at least 8 s (`MIN_SECTION_SECONDS`), the one
  whose other non-overlapping matches cover the most beats becomes a section and all its
  matches get its letter; then the same again on what's left.
- **Labels and coverage:** letters in order of first appearance, not "verse"/"chorus".
  The whole song is split into sections; stretches that never repeat get letters of
  their own, and a gap shorter than the minimum joins its neighbour.
- **Edges:** an edge moves to a chord change within one beat of it; where one chord runs
  on across the edge (a verse ending and the next starting on C), it stays on the beat.
- **Live charts:** only finished charts (`/analyze`, the `stopped` message) carry
  sections; live `chart` messages send `[]`, since a growing chart's letters would
  change every pass.
- `pipeline.analyze` returns a `Chart` (events plus the beats they were segmented on),
  so `find_sections` gets the beat grid. The beats are not part of the contract.

### How the rule was settled: six eval songs

The rule approved in the design, "longest repeat first, at least 16 beats, 75%", was
checked on six eval songs before committing, as agreed with the user. It picked units
far too long to practise with: Let It Be came out A B B with each B half the song,
Something and I Saw Her Standing There had sections over a minute long. Changing it to
"covers the most of the song" with a minimum in seconds (the beat tracker often counts
at double tempo: Let It Be at ~140 bpm) was tried in a scratch script at 75% and 85%:

| Song | Longest first, 75% | Covers most, 75% | Covers most, 85% (chosen) |
|---|---|---|---|
| I Saw Her Standing There | A B B A | A A B A A B A C | A A B A A B A C |
| Help! | A A A | A A A | A A A |
| Yesterday | A B B A | A A B B A C A | A B B C C B D B |
| In My Life | A B C C D B E | A B B B C | A B C B B D |
| Something | A B B A (74 s A's) | A B B A | A B C B D D A E B |
| Let It Be | A B B (half-song B's) | A×6 B A×10 | verse A and chorus D kept apart |

At 75% songs built on three or four chords (Let It Be) merge verse and chorus into one
letter; 85% keeps them apart and still matches Something's repeats despite the model's
chord variations. The cost is Yesterday's edges landing a chord late. The detector takes
22-741 ms on these songs, on top of the ~4 s analysis.

## Alternatives considered

- Audio self-similarity: separates verse from chorus even with the same chords and
  ignores chord-model errors, but edges fall anywhere and it needs more tuning.
- Longest repeat first: picks half the song when the second half repeats the first.
- Exact matching: one wrong chord turns AABA into ABCD. 75%: merges verse and chorus in
  songs with few chords.
- Edit distance on the chord sequence: ignores how long each chord lasts.
- Snapping every edge to the nearest chord change: moves an edge a whole bar when one
  chord spans it.
- Detecting sections in TypeScript, or a separate `/sections` endpoint: splits the
  analysis logic or the chart across two places.

## Consequences

- Every `Analysis` producer fills `sections`; the generated TS types carry it for 3.4b.
- Parts that never occur apart stay one section: Help!'s verse and chorus are one
  40 s "A". Verse and chorus with the same chords get the same letter.
- Some songs come out imperfect (Let It Be's second verse gets its own letter; Something
  has a 32 s "E"). The hand-picked chord-range loop (ADR-0035) stays as the fallback.
- No eval metric scores sections yet; the six-song table is the reference if the rule
  changes again.
