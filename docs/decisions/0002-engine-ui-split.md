# 0002. Engine/UI split: Python FastAPI engine + browser UI over WebSocket

**Status:** Accepted
**Date:** 2026-12-09

## Context

The product needs both heavy DSP/ML (librosa, music21, the BTC chord model — all
Python) and a responsive UI with live audio capture, which requires a browser
(`getUserMedia`).

## Decision

A Python backend (FastAPI) is the analysis engine; a browser frontend (Vite + React +
TypeScript) is the UI and owns all audio capture. They communicate over a WebSocket
(binary audio frames in, chart updates out) plus a REST endpoint for file upload.

## Alternatives considered

- A single Python desktop app capturing audio via PyAudio/sounddevice — rejected: mic
  capture on Windows is fragile, and it blocks the "phone over Wi-Fi" future milestone,
  which needs capture to already live in a browser.
- A pure JS/WASM engine with no Python — rejected: BTC and music21 are Python, and
  porting either to WASM isn't worth it for a personal tool.

## Consequences

Python never opens a microphone. This is the seam that makes "phone over Wi-Fi" an
additive config change later rather than a rewrite (see §5 of the roadmap).
