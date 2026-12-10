# 0021. Vendoring BTC: location, weight fetching, and patch scope

**Status:** Accepted
**Date:** 2026-12-09

## Context

Task 1.1 asked to vendor BTC-ISMIR19, patch it for Python 3.11/modern dependencies,
and reproduce its demo output. Three structural questions came up that have
consequences beyond this one task - how any future vendored third-party ML code gets
organized - so they're recorded here rather than left as unstated conventions.

## Decision

**Location: `vendor/btc/`, a new top-level directory outside `engine/`.** Patched
third-party code is kept clearly separate from our own work and from the
import-linter layer contract, which only governs `engine/` (`root_package = "engine"`
in `pyproject.toml`) and would have nothing meaningful to say about foreign code
anyway. Task 1.2's `engine/models/btc.py` will import from here behind the
`ChordModel` interface (ADR-0009) - `vendor/btc/` is the dependency, not a layer.

**Weight fetching: a download script into a gitignored directory.**
`scripts/fetch_btc_assets.py` downloads the two pretrained checkpoints and the demo
`example.mp3` from upstream's raw file content into `vendor/btc/assets/`
(`vendor/*/assets/` in `.gitignore`), run via `make fetch-btc-assets`. They can't be
committed: `example.mp3` is audio (CLAUDE.md's "no audio files in git"), and all three
exceed pre-commit's 512KB large-file guard regardless.

**Vendor scope: the whole repo, minus binaries and documentation images.** Every
`.py`/`.yaml` source file is vendored and, where actually needed, patched - including
training-only files (`train.py`, `audio_dataset.py`, `utils/chords.py`, ...) that no
current task runs. `png/` (upstream's README illustrations) is skipped: not needed
for any functionality, and `attention.png` alone (1.6MB) would violate the large-file
guard.

**Patch scope: fix what's needed, verified by actually running it; don't blanket-fix
unverified code paths for a security-relevant parameter.** The full patch list and
reasoning live in [`vendor/btc/VENDORED.md`](../../vendor/btc/VENDORED.md), which this
ADR doesn't duplicate. The one judgment call worth calling out here: `torch.load`
appears 8 times across the vendored files, but `weights_only=False` was only added to
the one call site this task's gate actually exercises (`test.py`). The other seven
(training checkpoint resume) likely need the same fix, but `weights_only=False`
permits arbitrary pickle deserialization - a real parameter to change deliberately,
not applied speculatively across code nothing here has run.

## Alternatives considered

- `engine/models/btc_vendor/` (inside `engine/`) - rejected: mixes patched foreign
  code into a layer import-linter enforces rules on, and blurs "our code" vs.
  "their code".
- Document manual weight download instead of a script - rejected: trivial to
  automate safely (a fixed, known upstream URL, nothing executed), and task 1.2 will
  need the same files again.
- An inference-only vendored subset - rejected: it's all small text files, so the
  marginal cost of vendoring the rest is low, and a complete mirror is easier to diff
  against upstream later than a partial one would be.

## Consequences

Three new runtime dependencies beyond what task 0.5 already added: `torch`, `librosa`,
`mir-eval`, `pretty-midi`, `pyrubberband`, `pyyaml`, `pandas` (the Python package only
- the `rubberband-cli` system binary `pyrubberband` wraps is not installed, since
nothing currently run needs it). `pyproject.toml`'s ruff config now excludes `vendor/`
(`extend-exclude`), since linting third-party code to our own style conventions would
make it harder, not easier, to diff against upstream.
