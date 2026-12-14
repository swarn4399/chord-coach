# 0039. Downsampler: our own windowed-sinc resampler, allocation-free; capture wiring in 3.1b

**Status:** Accepted
**Date:** 2026-12-14

## Context

ADR-0003 has the browser capture the mic, resample it to 22.05 kHz mono in an
AudioWorklet, and stream it over the WebSocket. Task 3.1 was "AudioWorklet downsampler",
gated by a unit test that a resampled sine keeps its frequency. A worklet processor can't
run in vitest, and nothing would load one until the mic and WebSocket wiring exist.
Mics usually run at 48 kHz, which isn't a whole multiple of 22.05 kHz (160:147).

## Decision

Decided with the user on 2026-12-14:

- **3.1 is the DSP only**: `web/src/capture/resample.ts`, a pure module with a streaming
  `Resampler` and `mixToMono`. The AudioWorklet processor, `getUserMedia` and a Record
  button move to a new task **3.1b**, so the processor lands with the code that loads it
  and browser-only problems turn up before the WebSocket protocol (3.2).
- **Our own resampler**, not the browser's: a Blackman-windowed sinc low-pass at
  0.45 × the output rate (about 9.9 kHz), applied at fractional input positions. It
  handles any whole input rate at or above 22.05 kHz.
- **Allocation-free while processing.** All buffers are made in the constructor, and
  `process(input, output)` writes into a caller-supplied array and returns the count
  (`maxOutputLength` sizes it). On the audio thread, garbage collection can cause clicks.
- **Float32 output in [-1, 1]**, mono by averaging the channels. The wire format is
  3.2's decision.
- **Tests:** the gate (440 Hz and 8 kHz sines from 48 kHz and 44.1 kHz stay within 1 Hz),
  plus feeding 128-sample blocks gives exactly the same output as feeding the signal
  whole, and a 15 kHz tone ends up at least 40 dB below a 440 Hz one.

Implementation choices:

- The read position is an integer (input samples × output rate), so block boundaries
  never change the result; the block test checks exact equality.
- The kernel is tabulated once (256 points per input sample, linear interpolation), so
  processing calls no trigonometry.
- The kernel's half-width is 24 output samples (about 105 taps at 48 kHz). Measured:
  flat to 9 kHz, about −7 dB at 10 kHz, below −50 dB from 11 kHz, about −98 dB at
  15 kHz, and about 38 ms of CPU per second of 48 kHz audio in Node.
- A too-short output array throws a `RangeError` instead of silently dropping audio.

## Alternatives considered

- Resampler plus a worklet processor in 3.1: the processor would sit unloaded and
  untested until 3.2.
- `new AudioContext({ sampleRate: 22050 })`, letting the browser resample: much less
  code, but Firefox has historically refused to connect a mic to a context at a
  different rate.
- Decimating or interpolating linearly without a low-pass: content above 11 kHz would
  alias into the range where the chords are.

## Consequences

- The resampler is only proven in Node until 3.1b runs it on the audio thread.
- Output lags input by the kernel's half-width (about 1 ms), and the last ~1 ms of input
  stays buffered until more arrives. 3.1b decides whether stopping flushes it.
- ADR-0003's consequence still holds; the DSP it describes is 3.1 and the worklet is 3.1b.
