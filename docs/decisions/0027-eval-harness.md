# 0027. Eval harness: 10 Isophonics Beatles songs, model registry built now

**Status:** Accepted
**Date:** 2026-12-10

## Context

Task 1.5 asked for a `mir_eval` harness, 10 annotated songs and a committed
`eval/baseline.json`, scored "within a reasonable range of BTC's published numbers".
Four questions had to be settled: where the songs come from, how code outside
`engine/models/` gets a model (CLAUDE.md forbids importing `BtcModel` directly, and
ADR-0023 deferred the registry), what exactly gets scored, and what "reasonable range"
means.

## Decision

Decided with the user on 2026-12-10:

- **Songs: 10 Isophonics Beatles tracks** (listed in `eval/songs.py`), spread across
  albums from *Please Please Me* to *Let It Be*. This is the standard benchmark, so the
  numbers are comparable with the BTC paper.
- **Annotations are fetched, not committed.** The Isophonics site gives no licence
  terms. `make fetch-eval-annotations` downloads the archive, checks its SHA-256, and
  extracts only the 10 `.lab` files into git-ignored `eval/data/`.
- **Audio is the user's own copy** at `eval/data/audio/<song id>.<ext>`, also
  git-ignored.
- **`engine/models/registry.py` is built now** (`load_model(name) -> ChordModel`),
  reversing ADR-0023's deferral one task early. The harness and the 1.7 CLI both need
  a model without naming `BtcModel`.

Implementation choices that follow from those:

- **What is scored is the pipeline's output:** `model.predict` -> `segment()` (no beat
  grid; beats only set `is_passing`, which scoring ignores) -> `vocab.to_harte_label`,
  with gaps written as `N`. This is BTC's own argmax decoding, the same as the paper's
  no-CRF row.
- **Metrics: the paper's seven large-vocabulary WCSR metrics** (root, thirds, triads,
  sevenths, tetrads, majmin, mirex), from `mir_eval.chord.evaluate`. The song average
  is weighted by annotated duration.
- **Regression gate:** `make eval` fails if any metric drops more than 0.005 (0.5
  points) below `eval/baseline.json`. `make eval-baseline` rewrites the baseline.
- **Task 1.5's gate, "within a reasonable range" of the paper:** no metric more than 5
  points below BTC's published large-vocabulary score (agreed with the user). Scores
  above the published ones are expected; see Consequences.
- **Harness code lives in a top-level `eval/` package** (docs/architecture.md). It
  is not installed, so pytest's `pythonpath = ["."]` makes it importable, and mypy
  covers it.

## Alternatives considered

- McGill Billboard: BTC never trained on it, but each audio file must match the exact
  release the annotations were timed to.
- Hand-annotating songs the user wants to learn: most relevant, but hours per song and
  no published number to compare against.
- GuitarSet: freely downloadable audio, but solo guitar, not full-band mixes.
- The harness takes a `ChordModel`, and only the entry script imports `BtcModel` as a
  documented exception: rejected in favour of the registry, which the CLI needs anyway.

## Consequences

- **The scores are optimistic.** BTC's published numbers come from 5-fold
  cross-validation over Isophonics, Robbie Williams and UsPop2002. The released
  checkpoint was very likely trained on all of that, including these 10 songs.
  Expect scores at or above the published ones. A large drop *below* them points to a
  pipeline bug or an audio/annotation timing mismatch, not to the model.
- **The baseline is a regression check, not a measure of generalisation.** Unseen
  material comes later: the user's corrections (task 4.6).
- `to_harte_label` writes no bass note, because no model sets `bass_pitch_class` yet.

## Result

The first baseline (2026-12-10), duration-weighted over the 10 songs, against BTC's
published large-vocabulary scores:

| Metric | Baseline | Paper |
|---|---|---|
| root | 87.3 | 83.5 |
| thirds | 86.3 | 80.8 |
| triads | 85.5 | 75.9 |
| sevenths | 78.7 | 71.8 |
| tetrads | 75.7 | 65.5 |
| majmin | 87.7 | 82.3 |
| mirex | 88.3 | 80.8 |

Every metric is above the paper's, consistent with the training overlap above. The
weakest song on sevenths is *Here, There and Everywhere* (58.1).

The first run surfaced a real bug: `segment()` events overlapped their neighbours by
float rounding, which `mir_eval` rejects. Fixed with a failing test first in `110fd86`.
