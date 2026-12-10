# 0003. Audio capture: in the browser, 22.05 kHz mono PCM

**Status:** Accepted
**Date:** 2026-12-09

## Context

Following [0002](0002-engine-ui-split.md), capture lives in the browser. The exact
path and format still needed deciding.

## Decision

`getUserMedia` → `AudioWorklet` → resample to 22.05 kHz mono PCM → stream over the
WebSocket. Also support file upload and `getDisplayMedia` (tab/system audio) as
alternate sources. Python never opens a mic.

## Alternatives considered

- Capturing in Python via `sounddevice`/`pyaudio` — rejected per 0002.
- Streaming at the browser's native sample rate (typically 48 kHz) — rejected: BTC
  expects 22.05 kHz, and halving the rate halves the WS bandwidth for no quality loss
  to the model.

## Consequences

The `AudioWorklet` downsampler (task 3.1) is one of the few browser-side modules with
real DSP complexity and needs its own unit test (resampled sine frequency preserved).
