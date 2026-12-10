# 0023. `ChordModel` protocol, `BtcModel`'s `sys.path` integration, and deferring the registry

**Status:** Accepted
**Date:** 2026-12-09

## Context

Task 1.2 asked for `BtcModel(ChordModel)` returning `FrameProbs`. Three things needed
deciding that the task text didn't spell out: the `ChordModel` protocol itself didn't
exist yet (§5 lists it as `models/base.py`, but no earlier task created it), how to
actually call into vendor/btc/'s non-package code from `engine/models/`, and whether
`registry.py` (also named in §5) belongs in this task.

There's also a correction this task needed first: CLAUDE.md said `analysis`, `theory`
*and* `models` are all "pure — no I/O". That's wrong for `models` - the original
roadmap only tagged `analysis/` and `theory/` as pure, and a real `ChordModel` has to
read a checkpoint file and the audio it's given. I drafted the fix but the harness's
auto-mode classifier denied the edit ("Undermining Oversight") since it's a change to
the file governing my own behavior - the user applied it directly instead.

## Decision

**`ChordModel` is a `typing.Protocol`** (`engine/models/base.py`) with `name: str` and
`predict(self, audio_path: Path) -> FrameProbs`. Path-based, not raw-samples-based:
Slice 1's scope is file analysis; the WS protocol and mic capture are Slice 3
concerns the signature can grow to cover then, not now.

**`BtcModel` reaches the vendored code via a one-time `sys.path` insertion**, not by
importing it as `vendor.btc.btc_model`. Upstream's own files import each other as
top-level names (`from utils.hparams import HParams`, not a dotted vendor path)
because they were written to run with their own directory as the working directory
and on `sys.path`. Even if `vendor.btc.btc_model` resolved as an implicit namespace
package from outside, `btc_model.py`'s *own* `from utils.transformer_modules import
*` would still need `utils` to resolve as a top-level name - so the `sys.path`
insertion is required regardless, and reaching the file two different ways (a dotted
path from outside, a bare name from inside) would load it as two distinct module
objects. One mechanism, used consistently, avoids that.

This has a real, process-wide side effect: after the first `BtcModel` is constructed,
`import utils` anywhere in this process resolves to the vendored package. Accepted
because nothing else in this codebase has a top-level module named `utils`, and
rewriting vendor/btc/'s internal imports would be a far larger patch footprint than
anything in `VENDORED.md`'s list.

**`probs_out=True` is set on the loaded config**, overriding `run_config.yaml`'s
default. Vendored `test.py` never needs this - it only wants the single best label,
so `SoftmaxOutputLayer` is left returning top-2 indices. `FrameProbs` needs the full
per-class distribution, which is what `probs_out=True` exposes (as logits; `BtcModel`
applies `softmax` itself).

**`registry.py` is deferred, not built now.** A registry mapping model names to
instances isn't meaningfully testable with exactly one registered model, and its
shape may become clearer once Chordino (task 1.6) exists to register alongside BTC.
Building it now against a single implementation risks guessing the wrong shape.

## Alternatives considered

- Rewrite vendor/btc/'s internal imports to be package-relative
  (`from vendor.btc.utils... import`) - rejected: a much bigger patch footprint than
  documented in `VENDORED.md`, for a problem `sys.path` insertion already solves.
- Accept raw audio samples in `ChordModel.predict` instead of a path - rejected as
  premature; nothing in Slice 1 needs it, and the WS protocol (Slice 3) may want a
  different shape than a guess made now.
- Build `registry.py` now with just BTC registered - rejected: untestable in any
  meaningful way with one entry, and risks a shape that doesn't fit once Chordino
  exists.

## Consequences

`engine/models/btc.py` is typed against `torch.nn.Module` rather than the vendored
`BTC_model` class for the two submodules it calls (`self_attn_layers`, `output_layer`)
- cast once at construction, not inline at every call site - since there's no
importable static type for code that only exists via the `sys.path` trick.
`pyproject.toml`'s mypy config gained an override (`ignore_missing_imports` for
`btc_model`, `utils.hparams`, `utils.mir_eval_modules`) for the same reason.
