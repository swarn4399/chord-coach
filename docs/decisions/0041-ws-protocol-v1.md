# 0041. WebSocket protocol v1: one recording per connection into an AudioBuffer

**Status:** Accepted
**Date:** 2026-12-14

## Context

Task 3.2 asked for WebSocket protocol v1 and ingestion into an `AudioBuffer`, gated by
a test where a fake client streams a WAV and the server's buffer must be identical.
The WebSocket protocol is a contract under CLAUDE.md, so its shape, versioning and
validation needed deciding, as did whether the page streams to it yet.

## Decision

Decided with the user on 2026-12-14, one question at a time:

- **Scope: the server side and the page.** While recording, the page streams its
  ~100 ms chunks (ADR-0040) to the server, so the protocol is proven from the real
  browser before 3.3 adds re-analysis.
- **Endpoint `/record`**, reached through Vite's dev proxy with `ws: true`.
- **v1 messages, only what 3.2 needs** (`engine/server/protocol.py`):
  - page → server: `start` (`protocol_version` + the existing `AudioClip` header), then
    binary audio frames, then `stop`;
  - server → page: `stopped` with the number of samples buffered, or `error` with a
    message, after which the server closes the connection.
  Chart updates are 3.3's, added then as v2.
- **Audio frames are float32 little-endian**, the worklet's output unchanged
  (~88 KB/s); the round trip is exact.
- **The version travels in `start`.** `PROTOCOL_VERSION = 1`, mirrored by a
  `Literal[1]` so the generated TypeScript type pins the page to it. The server checks
  the version before validating the rest, so a mismatch gets a plain error.
- **Strict validation.** An error and a close for: a sample rate other than 22,050 Hz,
  a wrong version, audio or `stop` before `start`, a second `start`, anything after
  `stop`, unparseable or invalid text, or a binary frame that isn't whole float32
  samples.
- **One connection is one recording.** The buffer belongs to the connection and is
  dropped when it closes, including on a drop. No resuming.
- **`AudioBuffer` lives in `engine/analysis/audio_buffer.py`**: pure, a list of float32
  chunks joined when read, so 3.3's progressive analysis can use it.
- **TypeScript types are generated** by `make gen-types` (with fixtures), as for the
  core types, so the page's messages can't drift from the server's.
- **New runtime dependency: `websockets`**, uvicorn's default WebSocket implementation.
- **The page connects before opening the mic.** If the server can't be reached, the mic
  is never opened. If the server errors or the connection drops mid-recording, the mic
  stops, the reason shows, and what was captured stays playable. There's no `started`
  reply: a rejected start arrives as an error within milliseconds and takes that path.
- **After Stop** the button shows a disabled "Stopping…" until `stopped` arrives. The
  final line adds "· server received N samples", which must equal the page's count.
- **Tests:** the gate (a seeded sweep plus noise written as a float32 WAV, streamed in
  2,205-sample frames with a short last one, then compared exactly, through a FastAPI
  dependency override of `new_audio_buffer`), one test per rejection, `AudioBuffer`,
  the generated fixtures, the page's client with a fake socket, and `RecordControls`.

Implementation choices:

- The endpoint sits in `engine/server/app.py` beside `/analyze`; no `routes/` folder yet.
- The server closes with code 1008 (policy violation) after an error.
- The gate test writes its WAV with `soundfile`, which ships no type information; a mypy
  override marks it untyped, as for `mir_eval` (approved by the user mid-build).
- Chunks are typed `Float32Array<ArrayBuffer>` from `mic.ts` on (a types-only change to
  3.1b's file, approved mid-build), since `WebSocket.send` won't take a buffer that
  might be shared memory, and the worklet's transferred chunks never are.
- Defaulted fields such as `type` come out optional in the generated TypeScript, as for
  the core types; the page tells replies apart by their fields.

## Alternatives considered

- Server only, with browser streaming in 3.3: the protocol would first meet a real
  client in the same task as re-analysis.
- Defining chart updates in v1 now: speculative until 3.3's stabilisation design.
- Int16 frames: half the bandwidth, but rounding on both sides and a weaker "identical".
- The version in the URL (`/ws/v1`): a mismatch shows only as a failed connection.
- Accepting any sample rate, or reporting errors without closing: looser rules for a
  protocol with exactly one client, where any error is a bug.
- Resumable sessions: reconnect machinery nobody needs on localhost.
- `uvicorn[standard]` or `wsproto`: more packages, or a less common implementation.

## Consequences

- `CONTRACTS_SCHEMA_VERSION` stays 2: `AudioClip` is reused unchanged.
- 3.3 bumps the protocol to v2 when it adds chart updates.
- A connection drop loses that recording on the server; the page keeps its own copy for
  playback.
