# 0042. Progressive re-analysis: whole-buffer passes, a commit line 10 s back, protocol v2

**Status:** Accepted
**Date:** 2026-12-15

## Context

Task 3.3 asked for the scheduler that re-analyses a mic recording as it grows (ADR-0004:
every ~5 s, one full pass on Stop) and for chart stabilisation. The gate: chords already
shown flip less than N times on a replayed recording. ADR-0041 left chart updates to a
protocol v2. `pipeline.analyze` and `ChordModel.predict` take a file path; the buffer
holds samples.

Measured before deciding, on this laptop (i7-1165G7, CPU only):

- A warm full BTC pass on a 4 min song takes ~4 s, so whole-buffer passes every 5 s keep
  up to roughly 4-5 minutes of audio.
- With passes every 5 s over the first 90 s of three eval songs (Let It Be, Michelle,
  Something), a shown chart point changed label 23-104 times (Detailed), 44-118 (Simple)
  and 40-86 (`is_passing`). Every Detailed change was within 5 s of the end of the audio;
  Simple and passing flags reached back up to 9 s. BTC computes features and classifies
  in fixed 10 s chunks from the start, so a finished chunk's labels never change.
- BTC crashed on audio of 10 s or less. Fixed first, as its own bug fix (vendored patch
  in `vendor/btc/VENDORED.md`), so the first live pass can come at 5 s.

## Decision

Decided with the user on 2026-12-15, one question at a time:

- **Scope: the server side, with the page in a new task 3.3b.** 3.3 is the scheduler,
  stabilisation, protocol v2 and the gate. The page only changes so Record keeps
  working: it sends version 2 and ignores charts. Drawing the live chart is 3.3b's.
- **Each pass covers the whole recording so far**, through a new
  `pipeline.analyze_samples(samples, sample_rate_hz, model)`: a temporary float32 WAV,
  then the same `analyze` as a file. `ChordModel` is unchanged. `soundfile` becomes a
  direct runtime dependency (it was already installed for librosa).
- **A pass starts when the buffer has grown by 5 s since the last one and none is
  running**; one that would overlap is skipped, not queued. Passes run in a worker
  thread (`asyncio.to_thread`) so audio keeps arriving.
- **Stabilisation is a commit line 10 s behind the end of the audio**
  (`engine/analysis/stabilize.py`, pure). A chord ending by then is committed: its
  label, times, `is_passing` and Simple view are frozen for the rest of the recording.
  Later passes only replace what comes after the last committed chord; a chord spanning
  the line is cut at it. The newly committed and the provisional parts are simplified
  separately, so a Simple merge can't reach back across the line. 10 s is beyond the
  furthest change measured (9 s), and a plain distance rather than BTC's chunk edge,
  so it doesn't depend on one model's internals.
- **On Stop, the final pass replaces the whole chart**, committed chords included, so a
  recording gets the same chart as the same audio analysed as a file. A pass still
  running at Stop is waited for and its result discarded. An empty recording gets an
  empty chart.
- **Protocol v2** (`PROTOCOL_VERSION = 2`, `Literal[2]`): `ChartMessage` (`analysis`, the
  whole chart in both views, and `committed_until`, the commit line in seconds) after
  each pass; `StoppedMessage` gains the final `analysis`. `song_id` is fixed per
  recording. `CONTRACTS_SCHEMA_VERSION` stays 2: `Analysis` is reused unchanged.
- **A pass that raises** is reported with an `ErrorMessage` and the connection closes.
- **Placement:** stabilisation in `analysis` (pure), `analyze_samples` in `pipeline`,
  the per-recording scheduler in `engine/server/progressive.py`. The model reaches
  `/record` through a `record_model` dependency, so tests can use a fake one.
- **Gate:** the first 90 s of Let It Be replayed with real BTC, in step with the server
  (5 s of audio, then wait for that pass's chart). N = 1: committed chords may change
  zero times. Provisional changes are reported, not limited. The final chart must equal
  `analyze_samples` on the same audio. Skipped without the checkpoint or the eval
  audio. Result: 0 committed changes in both views, against 37 provisional (Detailed)
  and 38 (Simple); the final chart matches.

Implementation choices:

- Sketched two shapes (architect skill): a pure `stabilize(previous, events,
  audio_seconds) -> StableChart` over an immutable value, or a stateful `Stabilizer`.
  Built the first: `ProgressiveAnalysis` is the one owner of the buffer, the chart and
  the running pass, and the rule is tested as input to output.
- The handler stays the only place that reports errors: a failed pass surfaces with the
  next audio frame (within ~100 ms while recording) or at Stop. It closes with 1011
  (internal error), not the protocol violations' 1008.
- When the connection drops, a running pass is abandoned; its thread runs to the end.
- The model loads on the first `/record` connection, as for `/analyze`, then stays
  cached.
- Committed chords keep their ids, so 3.3b can tell them apart across charts.

## Alternatives considered

- End to end in one task, or server only without the protocol: a larger task, or v2
  untested from both ends.
- A sliding window of recent audio: cheaper per pass, but beat tracking loses context
  and the window seams become flips of their own.
- Passing samples to `ChordModel`: changes both models and BTC's vendored feature code
  to save milliseconds of WAV writing.
- Freezing every chord once shown: locks in exactly the guesses most often wrong.
- Hysteresis (change only after k disagreeing passes): committed chords could still
  change, and it needs tuning.
- Committing at BTC's 10 s chunk edges: a little sooner, but tied to one model.
- On Stop, only finishing the provisional part: a recording and the same audio as a
  file would get different charts.
- A `provisional` flag on `ChordEvent`: a core contract change for something only a
  live recording needs.
- Sending only what changed, or a separate final-chart message before `stopped`: more
  ordering for the page to get right, for no gain on localhost.
- A threshold on provisional changes in the gate: it would measure BTC, not this code.

## Consequences

- A chord becomes final 10-15 s after it's played; until then it's provisional.
- Past ~4-5 minutes a pass takes longer than 5 s, so charts come less often; nothing
  breaks.
- Stop now takes as long as one full pass (a few seconds for a few minutes of audio)
  plus any running pass.
- In the Simple view, a passing chord at the start of a newly committed stretch can't
  stretch the committed chord before it, which leaves a sub-beat gap there.
- With the BTC fix, the first chart arrives at 5 s.
- 3.3b draws the live chart: provisional chords shown differently, the final chart on
  Stop, and how a recording shares the panel with a loaded file.
