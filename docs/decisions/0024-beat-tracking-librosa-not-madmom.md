# 0024. Beat tracking: librosa, not madmom - a documented investigation

**Status:** Accepted
**Date:** 2026-12-09

## Context

[ADR-0012](0012-python-env-uv.md) explicitly flagged this in advance: *"If madmom
won't build on Windows, ask the user before falling back to librosa beats."* Task
1.3 needed a real beat-tracking function, so this got resolved for real rather than
assumed. The investigation went through several rounds as new facts surfaced, each
one checked with the user rather than guessed at - recorded here in full since the
reasoning (and the dead ends) are worth keeping, not just the conclusion.

## What was actually tried, in order

1. **`uv add madmom` cold.** Failed: `ModuleNotFoundError: No module named 'Cython'`
   - madmom's `setup.py` needs Cython at build time but doesn't declare it as a build
   dependency (a packaging bug in a package last released in 2018).

2. **Added `Cython` via `[tool.uv.extra-build-dependencies]`.** Got past that, hit a
   harder wall: `error: Microsoft Visual C++ 14.0 or greater is required.` madmom
   ships **no prebuilt wheels at all, for any platform** - only a source distribution
   with Cython extensions, and this machine had no C++ compiler.

3. **Checked for a way around installing a compiler.** `BeatNet` (a modern
   RNN+particle-filter tracker) looked promising but lists `madmom` directly in its
   own `requires_dist` - it wraps madmom, it doesn't avoid it. `essentia` ships
   wheels only for macOS and Linux, none for Windows. No escape route existed that
   avoided the compiler question entirely.

4. **Considered WSL as an alternative to installing the compiler natively.**
   Checked: WSL wasn't installed, and `Get-WindowsOptionalFeature` itself errored
   with "operation requires elevation" - enabling WSL needs the same admin rights
   the native route needs. It wasn't a way around the obstacle, just a differently
   shaped path to the identical one - and it would have added a permanent
   cross-process adapter (a second Python environment, IPC across the WSL boundary,
   and code that can't live in the "pure" `analysis/` layer per CLAUDE.md) to solve a
   problem specific to this one Windows machine lacking a compiler. That complexity
   wouldn't even carry over usefully to the eventual Linux deployment target
   (ADR-0011's HF Space), where a compiler is normally just available. Native build
   tools, once installed, solve the problem identically to how Linux already would.

5. **User installed the VC++ Build Tools with admin rights**
   (`Microsoft.VisualStudio.2022.BuildTools`, VCTools workload). `uv add madmom`
   then **built and installed successfully.**

6. **`import madmom` failed anyway:** `ModuleNotFoundError: No module named
   'pkg_resources'` - `pkg_resources` was removed from `setuptools` starting at
   v82.0.0 (confirmed via setuptools' own changelog), and nothing in this project
   had pinned an older one.

7. **Pinned `setuptools<82`.** `pkg_resources` came back (with a deprecation
   warning), but `import madmom` then failed on something setuptools couldn't fix:
   `ImportError: cannot import name 'MutableSequence' from 'collections'` -
   `collections.MutableSequence` was deprecated in Python 3.3 and **hard-removed in
   Python 3.10**. This project is on 3.11.

8. **Checked how widespread that is.** `collections.MutableSequence` appears in
   `madmom/processors.py`, which defines `SequentialProcessor` - a foundational base
   class used throughout the package, not a leaf module. A grep for deprecated NumPy
   aliases (`np.float`, `np.int`, `np.bool`, ...) across the installed package
   matched **~20 files** (signal processing, feature extraction, I/O, and evaluation
   modules). This is a materially bigger vendoring effort than BTC's (ADR-0021: ~4
   files, a handful of occurrences each, one demo script to validate against). There
   is no equivalent demo script for madmom's beat tracker to validate a patched copy
   against, and import hadn't even succeeded yet - further issues were likely once
   actually running `DBNBeatTrackingProcessor`.

## Decision

**Use `librosa.beat.beat_track` for beat tracking now.** It's already a dependency,
pure Python/NumPy (no compiled-extension risk), well-maintained, and good enough to
build and test `segment()`'s beat-alignment and passing-chord logic against.

**Revisit madmom later, informed by real evidence, not guessed at now.** If the
eval harness (task 1.5) or a real listening check (task 1.7, 🎧) shows beat-tracking
quality is an actual bottleneck - not hypothetically, but observed - vendoring and
patching madmom the way BTC was vendored becomes a scoped task of its own, with a
clear reason rather than a precaution.

## What librosa's batch design costs us, honestly

- **Accuracy on expressive/non-strict-tempo music** (rubato, syncopation, quieter
  passages) is weaker than madmom's RNN+DBN tracker, which is trained on real
  recordings and tracks tempo as a continuously-updated hidden state rather than one
  fixed estimate per clip.
- **Progressive/live re-analysis (ADR-0004, gated by task 3.3)** is the sharper,
  architectural cost: librosa's beat tracker is a *batch* algorithm - re-running it
  on a growing buffer re-estimates a new global tempo from scratch each time, which
  can retroactively shift already-shown beat positions. madmom's DBN is inherently
  sequential and wouldn't have this problem. Task 3.3 will need its own handling for
  this (e.g. keeping already-settled beats fixed and only extending the grid forward)
  regardless of which tracker is used eventually - noting this now so it isn't a
  surprise later.
- `mir_eval`'s chord-ID accuracy (the main model-quality metric) is **unaffected**
  either way - it scores estimated intervals against reference intervals directly,
  with no dependency on our beat grid.

## Alternatives considered

Covered in the investigation log above - `BeatNet` (wraps madmom), `essentia` (no
Windows wheels), WSL (same admin blocker, plus a permanent architectural cost that
outlives the problem it would solve), vendoring madmom now (the scope above).

## Consequences

No new dependency this task. The VC++ Build Tools are now installed on this
machine regardless - a capability retained for any future compiled dependency, not
wasted effort even though madmom itself didn't pan out. `analysis/beats.py` and
`analysis/segment.py` take beat times as a pure input either way, so swapping the
beat-tracking backend later (if task 1.5/1.7 evidence warrants it) only touches
whatever thin, I/O-performing layer calls into it - not `segment()`'s own logic.
