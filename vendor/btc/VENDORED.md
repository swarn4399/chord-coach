# Vendored: BTC-ISMIR19

**Source:** [jayg996/BTC-ISMIR19](https://github.com/jayg996/BTC-ISMIR19) ("A
Bi-Directional Transformer for Musical Chord Recognition", ISMIR 2019)
**Vendored from:** `master` branch, 2026-12-09
**License:** MIT (Copyright (c) 2019 Jonggwon Park) - see [`LICENSE`](LICENSE)

Why this model: see [ADR-0005](../../docs/decisions/0005-vocabulary-views.md) and
[ADR-0009](../../docs/decisions/0009-model-abstraction.md). This file documents the
*vendoring* decisions specifically - see
[ADR-0021](../../docs/decisions/0021-vendor-btc.md) for the fuller rationale.

## What's here, and what isn't

All `.py`/`.yaml` source is vendored, including training-only files (`train.py`,
`train_crf.py`, `audio_dataset.py`, `utils/preprocess.py`, `utils/tf_logger.py`,
`utils/pytorch_utils.py`) that this repo doesn't currently exercise - this is a
complete mirror of upstream's code, not an inference-only trimmed subset, so it stays
easy to diff against the original and is ready if a later task needs training.

**Not vendored:**
- `png/` (documentation images from upstream's README) - not needed for any
  functionality, and `attention.png` (1.6MB) exceeds pre-commit's large-file guard.
- The two pretrained checkpoints and the demo `example.mp3` - see below.

## Model weights and demo audio

Upstream commits `test/btc_model.pt`, `test/btc_model_large_voca.pt` (~12MB each) and
`test/example.mp3` (~10MB) directly to git. This repo can't do the same:
CLAUDE.md's "no audio files in git" rule rules out `example.mp3`, and all three
exceed pre-commit's `check-added-large-files` guard (512KB) regardless.

Instead, `scripts/fetch_btc_assets.py` (`make fetch-btc-assets`) downloads all three
from upstream's raw file content into `assets/` here, which is gitignored
(`vendor/*/assets/` in `.gitignore`). Re-run-safe: skips files already present.

## Patches applied (search `chord-coach patch` in this directory)

All patches are deliberately minimal - compatibility fixes, not rewrites or style
changes. Each is commented in place with this same marker.

| File | What | Why |
|---|---|---|
| `utils/transformer_modules.py` | `np.float` → `float` | Removed in NumPy 1.24+; was always an alias for the builtin. |
| `utils/chords.py` | `np.int`/`np.bool`/`np.float` → `int`/`bool`/`float` (5 call sites) | Same as above. |
| `audio_dataset.py` | `np.bool` → `bool` | Same as above. |
| `utils/hparams.py` | `yaml.load(f)` → `yaml.safe_load(f)` | PyYAML 6+ removed the unsafe default loader this relied on. |
| `utils/logger.py` | `os.getcwd().split('/')[-1]` → `os.path.basename(os.getcwd())` | The original left `project_name` as the whole path on Windows (backslash-separated); cosmetic (a log-line prefix) but a real cross-platform bug on this dev machine. |
| `utils/mir_eval_modules.py` | `audio_file_to_features`: use the leftover chunk as the features when the 10 s chunk loop never ran | Audio of 10 s or less left `feature` unassigned and crashed with `UnboundLocalError` - every short clip, and a live recording's first 5 s pass (task 3.3). |
| `test.py` | `--audio_dir`/`--save_dir` default `./test` → `./assets`; hardcoded checkpoint paths `./test/*.pt` → `./assets/*.pt` | We never commit a `test/` dir of binaries (see above); `assets/` is where `fetch_btc_assets.py` puts them. |
| `test.py` | `torch.load(model_file)` → `torch.load(model_file, map_location=device, weights_only=False)` | Two separate issues: (1) PyTorch 2.6+ defaults `weights_only=True`, which can't unpickle this checkpoint's non-tensor entries (`mean`/`std`); provenance is known, so `False` is safe here. (2) The checkpoint was saved from a CUDA device - `map_location=device` loads it onto whatever device we actually have (CPU, per [ADR-0011](../../docs/decisions/0011-device-compute.md)). |

**Deliberately *not* patched:** the other `torch.load` call sites in `train.py`,
`train_crf.py`, and `utils/pytorch_utils.py` (training-checkpoint resume) likely need
at least the `weights_only=False` fix too, but nothing in this repo's current tasks
exercises them, so that hasn't been verified. `weights_only` is a security-relevant
parameter (`False` permits arbitrary pickle deserialization), so it's being changed
only where it's actually been confirmed necessary, not blanket-applied to unverified
code paths. Fix if/when training is actually attempted.

**Known non-functional, vendored as reference only:** `utils/tf_logger.py` imports
`tensorflow` and calls `scipy.misc.toimage` (removed from scipy years ago) - it's
legacy TensorBoard logging from the original training setup. Patching it would mean
adding `tensorflow` as a dependency for a training path nothing here currently uses;
not done. `train.py`/`train_crf.py` import it, so neither is runnable as-is without
further work.

**Not installed:** `pyrubberband` (the Python package) is a dependency and is
installed; the `rubberband-cli` *system binary* it wraps is not. It's only used by
`utils/preprocess.py` for training-time pitch augmentation, which this repo doesn't
currently run.

## Verifying this still works

```sh
make fetch-btc-assets
cd vendor/btc
uv run --project ../.. python test.py --voca True
```

Processes `assets/example.mp3`, writes `assets/example.lab` and `assets/example.midi`.
Verified 2026-12-09: produced a 257-second chord sequence (intro/outro correctly
tagged `N` for no-chord) centered on B major with F#7 dominants, 389 MIDI notes -
musically coherent output in the exact format upstream's `png/example.png` documents.
There's no machine-comparable reference `.lab` file upstream to diff against byte for
byte; this is what task 1.1's "matches the repo's reference labels" gate checks here.
