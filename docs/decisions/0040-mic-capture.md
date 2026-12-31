# 0040. Mic capture: Record beside the file picker, measured rate, playback after Stop

**Status:** Accepted
**Date:** 2026-12-14

**Note (2026-12-31):** the status line now shows only the time recorded (ADR-0066).

## Context

Task 3.1b (split from 3.1 by ADR-0039) runs the 3.1 resampler on the audio thread: an
AudioWorklet, `getUserMedia`, and a Record button. The gate is a browser check that
recording yields 22.05 kHz audio. How to show and check that, what the mic should do to
the sound, how the worklet hands audio to the page, and what Stop does all needed
deciding.

## Decision

Decided with the user on 2026-12-14, one question at a time:

- **Record sits beside the file picker**, the two ways to bring audio in. Its label is
  Record, then a disabled "Starting…" while the mic opens (no double start), then Stop.
- **A status line beside it measures the rate**: "Recording: 12.3 s, 271,215 samples ≈
  22,050 Hz, 123 chunks". The rate is samples received ÷ time elapsed, so a worklet
  that didn't resample would show ~48,000. After Stop it reads "Recorded: …".
- **After Stop, a player plays the recording back** as a 32-bit float WAV, exactly what
  the worklet produced, so audio-thread clicks or dropouts can be heard.
- **The browser's voice processing is off**: echo cancellation, noise suppression and
  automatic gain, which fade sustained chords and pump the level.
- **The worklet posts ~100 ms batches** (2,205 samples, ~10 messages a second). Each
  batch is a new array transferred to the page, the only allocation on the audio thread.
- **Stop releases the mic and closes the AudioContext**, as does unmounting mid-recording.
  It doesn't wait for the worklet's partly filled batch, so up to ~0.1 s at the end is
  dropped, plus the resampler's ~1 ms.
- **Mic errors get our own text** for blocked access and no mic, the browser's message
  otherwise, in a red line beside the button, separate from the analysis error.
- **Recording is independent of a loaded song**; the file picker stays enabled. How the
  two share the page is for 3.3, when recordings make charts.
- **The AudioContext runs at the mic's own rate**; the worklet builds the resampler from
  its global `sampleRate` (ADR-0039).
- **The worklet loads through Vite's `?worker&url`**, which bundles it with
  `resample.ts` and `batch.ts` into one file; no Vite config change.
- **Worklet globals are declared in the worklet file**, not via `@types/audioworklet`,
  so they don't appear valid elsewhere in the app.
- **Tests:** `Batcher` (batches join up across 128-frame blocks), the WAV encoder, and
  `RecordControls` with a fake mic. `mic.ts` and the worklet can't run in jsdom; the
  Chrome check is their test.
- **Out of scope:** tab/system audio, a level meter, a mic picker, saving the recording.

Implementation choices:

- The worklet node has no outputs, so nothing is played through the speakers; Chrome
  still runs such a node.
- The worklet assumes the 128-frame Web Audio render quantum.
- Chunks that arrive after Stop are ignored.

## Alternatives considered

- Showing only counts, or only the rate: either hides half of what's needed to judge it.
- Discarding the recording on Stop: smaller, but nothing to listen to until 3.2.
- Leaving the browser's voice processing on: simpler, but it damages music.
- One message per 128-frame block, or a shared-memory ring buffer: ~375 messages a
  second, or cross-origin isolation headers on every host.
- A stop handshake to flush the last batch: ~0.1 s at the very end doesn't matter for
  the chart; 3.2 can add one if the server needs every sample.

## Consequences

- The gate is checked in Chrome only; Firefox stays unverified.
- The status line's rate starts a little low (mic start-up latency) and settles as the
  recording goes on.
- 3.2 replaces the in-memory recording with streaming the same chunks to the server.
