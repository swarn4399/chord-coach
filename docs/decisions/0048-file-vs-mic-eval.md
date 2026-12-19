# 0048. File-vs-mic eval: real recordings, lined up by onsets, scored on the same span

**Status:** Accepted
**Date:** 2026-12-18

## Context

`make eval` scores BTC on clean files (ADR-0027). In real use the app hears a song through
a speaker and a laptop mic, so room echo, the speaker's and the mic's colouring, noise and
the page's resampling all stand between the song and the model. Task 3.5 measures how much
accuracy that costs on 5 eval songs, to know whether mic capture is good enough for v1.

## Decision

Decided with the user on 2026-12-18:

- **Recordings come from the page itself**, saved with the player's ⋮ → Download: the
  32-bit float WAV at 22.05 kHz the page builds after Stop, exactly what the analysis
  heard. They go in git-ignored `eval/data/mic/<song id>.wav`. No saving code; 4.1 brings
  a library.
- **The offset is found automatically** against the file version (`eval/align.py`). Both
  are turned into onset curves (librosa's onset strength, a value every ~11.6 ms), scaled
  so loudness doesn't count, and cross-correlated with the FFT; a parabola through the
  peak refines the offset below one step. It uses when things happen, not how they
  sound, so a mic's colouring doesn't matter. Simulated rooms put it within ~6 ms (worth
  ~0.3 points of accuracy at most).
- **Two checks keep a bad match from being scored**: the best match must be at least 1.2
  times the next best one more than 0.5 s away, and the recording's two halves, aligned on
  their own, must agree within 25 ms. Offsets, clarity and the halves difference are
  printed and recorded in the progress log.
- **The clarity threshold is 1.2, not the planned 1.5**, after measuring: aligning
  simulated recordings of the 5 songs against every song's file, right songs scored 1.42
  (I Saw Her Standing There: a steady fast beat makes a bar-off shift match almost as
  well) to 3.86, wrong ones up to 1.31, so no threshold separates them safely. The halves
  check does: right songs agree within 3 ms, wrong songs differ by 15 s or more (3.9 s or
  more on the first real recording). So the halves check is the main guard, and clarity
  only rules out near-ties between two shifts of the right song.
- **Both charts are scored over exactly the recorded span**, so the drop compares the
  same seconds. Both come from `engine.pipeline.analyze`, the app's own pipeline; the
  Detailed chart is scored, as in `make eval`.
- **Songs and setup**: I Saw Her Standing There, Help!, Yesterday, Something and Let It
  Be, one take each, the eval file itself played at 1× through the user's normal speaker,
  into the laptop's built-in mic. The setup is written down with the numbers.
- **`make eval-mic` is reusable and only reports.** Recordings depend on the room, so there
  is no baseline to gate on; it fails only when a recording can't be lined up.

## Alternatives considered

- A "Save recording" button, or the server writing recordings to disk: code for a
  five-recording task.
- Pressing Record as the song starts: reaction time and speaker delay vary by 0.1–0.5 s.
- Picking the offset with the best chord score: flatters the mic.
- Comparing the mic's span with the whole-song file score: different seconds.
- A one-off script: untested alignment, rebuilt the next time capture changes.
- Clarity 1.5: rejects the steady-beat song whose match is right; no clarity check at
  all: a near-tie, off by a beat in both halves, would pass the halves check unnoticed.

## Consequences

- Each run takes ~20 s per song (two BTC passes and the alignment).
- A recording must be of the same version as the eval file and played at 1×; anything
  else is refused, not scored.
- The mic-vs-file drop can be re-measured whenever capture or the model changes.
