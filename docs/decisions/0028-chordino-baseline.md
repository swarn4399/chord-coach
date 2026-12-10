# 0028. Chordino baseline: Sonic Annotator subprocess, change points as frames

**Status:** Accepted
**Date:** 2026-12-10

## Context

Task 1.6 asked for a Chordino baseline model scored by the same harness as BTC
(ADR-0009). Chordino is a C++ Vamp plugin (Mauch's NNLS Chroma), not a Python library,
and on this machine (Windows, Python 3.11):

- the `vamp` Python host has no Python 3.11 Windows wheel and would need MSVC to build;
- soundsoftware.ac.uk, the usual home of the plugin binaries, refused connections;
- the Vamp Plugin Pack 2.0 installer (AGPL-3.0) is the only working source of
  `nnls-chroma.dll`;
- Sonic Annotator 1.7 (GPL-2.0) has a win64 build on GitHub and reads mp3.

## Decision

Decided with the user on 2026-12-10:

- **`ChordinoModel` runs Sonic Annotator as a subprocess** and reads its CSV. No new
  Python dependency. `make fetch-chordino` downloads the win64 zip (SHA-256 checked)
  into git-ignored `vendor/sonic-annotator/`. The user runs the Vamp Plugin Pack
  installer once for `nnls-chroma.dll`.
- **One baseline file per model.** `eval/baseline.json` stays BTC's;
  `eval/baseline-chordino.json` is Chordino's. Run with `make eval MODEL=chordino`.

Implementation choices:

- **Chordino's default transform with `usehartesyntax` on** (committed as
  `engine/models/chordino_simplechord.n3`), so labels arrive as `A:min7`, `C/5`.
- **`parse_chord_label` now reads Chordino's flat roots** (`Eb`, `Ab`, `Bb`) **and
  drops a slash bass.** No model output carries a bass into `ChordEvent` yet; this
  matches BTC, which never outputs one.
- **Each Chordino change point becomes one `FrameProbs` frame with all probability on
  its label.** Chordino outputs labelled segments, not probabilities, so frames are not
  evenly spaced and every event's confidence is 1.0. `segment()` already ends each run
  at the next frame's start. Only the final frame borrows the first frame step as its
  length, and Chordino's final frame is always `N`, which produces no event.

## Alternatives considered

- Building the `vamp` Python module: needs MSVC Build Tools set up, and still needs the
  Plugin Pack for the DLL.
- Resampling Chordino's segments onto an evenly spaced grid: more frames and a hop size
  to choose, with no gain, since `segment()` doesn't need even spacing.
- Keeping all models in one keyed `baseline.json`: a format change to a file committed
  one task earlier.

## Consequences

- **Windows-only for now.** The model reads `sonic-annotator.exe`; the test that runs
  it skips when the binary is absent (as in Linux CI). Supporting Linux or macOS means
  fetching that platform's build and its plugin.
- **First scores** (duration-weighted over the 10 eval songs):

  | Metric | Chordino | BTC (baseline.json) |
  |---|---|---|
  | root | 81.2 | 87.3 |
  | thirds | 78.9 | 86.3 |
  | triads | 77.8 | 85.5 |
  | sevenths | 58.0 | 78.7 |
  | tetrads | 55.5 | 75.7 |
  | majmin | 79.8 | 87.7 |
  | mirex | 82.1 | 88.3 |

  Chordino has no training data, so its numbers aren't inflated the way BTC's likely
  are (ADR-0027). Part of BTC's lead on these songs is that overlap. BTC's clearest
  real advantage is on 7th chords (sevenths +20.7 points).
