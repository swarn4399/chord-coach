# 0025. `segment()`: beat-alignment rule, and no `ChordEvent` for "no chord"

**Status:** Accepted; the passing rule is superseded by [0030](0030-passing-means-shorter-than-a-beat.md)
**Date:** 2026-12-09

## Context

Task 1.3 asked for `segment()`: `FrameProbs` + beat times -> beat-aligned
`ChordEvent[]`, with sub-beat passing chords flagged (ADR-0006). Two things needed
a concrete, testable definition that the roadmap didn't spell out: what "aligned to
a beat" actually means, and what happens to frames whose best label is "no chord"
("N") or "unclassifiable" ("X") in BTC's vocabulary.

## Decision

**A `ChordEvent` is "passing" iff its start time doesn't fall within
`beat_alignment_tolerance_s` (default 0.05s) of any beat time.** Two refinements on
top of the literal rule:

- **No beat grid, or starting before the first tracked beat, never counts as
  passing.** A beat tracker's first detected beat is rarely at exactly `t=0`; a
  chord that starts before the groove is even established isn't a mid-beat
  deviation in any musical sense, so it defaults to stable rather than passing.
- Everything else is a straightforward nearest-beat distance check.

**Frames whose best label is `vocab.NO_CHORD_LABELS` ("N"/"X") produce no
`ChordEvent` at all** - a gap in the sequence means silence or an unclassifiable
stretch, not an error and not a `ChordEvent` with no meaningful root. `ChordEvent`
requires a real `root_pitch_class` (0-11); there's no "no chord" encoding for it.

**A run's `confidence` is the mean of its best-label probability across the frames
it covers,** not just the first or last frame's value - a simple, defensible choice
for what one number should represent over a span that may be several frames long.

**Chord-label parsing lives in a new `analysis/vocab.py`** (`parse_chord_label`),
not inlined in `segment.py` - the module is explicitly named in §5 architecture
("features, beats, segment, **vocab**, sections, progressive"), and task 1.4's
Simple/Detailed reducer belongs in the same file later. Only the parsing function
task 1.3 actually needs was built now; the reducer itself is not.

## Alternatives considered

- Extending `ChordEvent` with an optional/nullable root to represent "no chord" -
  rejected as a contract change (`core/types.py`) not warranted by this task; a gap
  in the sequence already communicates "no chord here" without one.
- Aligning to the *nearest* beat regardless of distance (always matching something)
  instead of a tolerance - rejected: it would make every chord "stable" by
  definition, which defeats the point of the flag.
- Using only the first frame's probability as a run's confidence - rejected: a mean
  is more representative of an often multi-frame span and barely more code.

## Consequences

`detect_beats()` (`analysis/beats.py`, librosa-backed per ADR-0024) and `segment()`
are independently testable: the gate test constructs a synthetic `FrameProbs` and a
synthetic beat grid directly, with no dependency on real audio or `BtcModel` at all.
