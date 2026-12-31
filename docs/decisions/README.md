# Architecture Decision Records

One file per decision, numbered in the order they were made. Use
[`template.md`](template.md) to start a new one. See the Workflow and Contract rules
in [`CLAUDE.md`](../../CLAUDE.md) for when an ADR is required.

| # | Title | Status |
|---|---|---|
| [0001](0001-product-scope.md) | Product scope: a personal learn-by-ear practice tool | Accepted |
| [0002](0002-engine-ui-split.md) | Engine/UI split: Python FastAPI engine + browser UI over WebSocket | Accepted |
| [0003](0003-audio-capture.md) | Audio capture: in the browser, 22.05 kHz mono PCM | Accepted |
| [0004](0004-progressive-analysis.md) | Progressive analysis: re-analyze every ~5 s, full pass on stop | Accepted |
| [0005](0005-vocabulary-views.md) | Chord vocabulary: BTC large-vocab, Simple/Detailed views | Accepted |
| [0006](0006-passing-chords.md) | Transitions: sub-beat passing chords, no voice-leading visuals in v1 | Accepted |
| [0007](0007-theory-pipeline.md) | Theory pipeline: key → Roman numerals → pattern matcher → cached LLM "why" | Accepted |
| [0008](0008-library-schema.md) | Library schema: SQLite, corrections stored separately from the chart | Accepted |
| [0009](0009-model-abstraction.md) | Model abstraction: `ChordModel` interface, Chordino baseline, mir_eval harness | Accepted |
| [0010](0010-practice-ux-v1.md) | Practice UX for v1: look-ahead, loop, slow-down, Simple/Detailed | Accepted |
| [0011](0011-device-compute.md) | Device and compute budget: laptop + localhost, Kaggle for batches | Accepted |
| [0012](0012-python-env-uv.md) | Python environment: uv-managed 3.11, locked, `--locked` everywhere | Accepted |
| [0013](0013-working-mode.md) | Working mode: Claude implements, the user judges by ear | Accepted |
| [0014](0014-repo-and-data-handling.md) | Repository location, visibility, and data handling | Accepted |
| [0015](0015-tooling-extras.md) | Tooling extras approved under Rule #1, and what was dropped | Accepted |
| [0016](0016-web-lint-oxlint.md) | Web lint tooling: oxlint instead of eslint | Accepted |
| [0017](0017-ci-pre-commit-backstop.md) | CI re-runs pre-commit hooks as a secrets/large-file backstop | Accepted |
| [0018](0018-engine-package-layout.md) | `engine` as the Python import root; layer packages created in 0.2 | Accepted |
| [0019](0019-pstack-review.md) | pstack-claude reviewed; `architect` and `deslop` adopted, adapted | Accepted |
| [0020](0020-core-contract-types.md) | Core contract types and the Python-to-TS generation pipeline | Accepted |
| [0021](0021-vendor-btc.md) | Vendoring BTC: location, weight fetching, and patch scope | Accepted |
| [0022](0022-models-layer-not-pure.md) | Correction: `models/` was never meant to be I/O-free | Accepted |
| [0023](0023-btc-model-wrapper.md) | `ChordModel` protocol, `BtcModel`'s `sys.path` integration, deferring the registry | Accepted |
| [0024](0024-beat-tracking-librosa-not-madmom.md) | Beat tracking: librosa, not madmom - a documented investigation | Accepted |
| [0025](0025-segment-design.md) | `segment()`: beat-alignment rule, and no `ChordEvent` for "no chord" | Accepted; passing rule superseded by 0030 |
| [0026](0026-simple-vocabulary-reducer.md) | Simple view: keep all 7ths, drop and merge passing chords | Accepted |
| [0027](0027-eval-harness.md) | Eval harness: 10 Isophonics Beatles songs, model registry built now | Accepted |
| [0028](0028-chordino-baseline.md) | Chordino baseline: Sonic Annotator subprocess, change points as frames | Accepted |
| [0029](0029-cli-adapter-layer.md) | `chord-coach analyze`: a CLI adapter layer beside `server` | Accepted |
| [0030](0030-passing-means-shorter-than-a-beat.md) | A passing chord is one shorter than a beat (replaces ADR-0025's start rule) | Accepted |
| [0031](0031-simple-merges-seventh-flicker.md) | Simple merges same-root 7th flicker into the triad; Simple's cutoff stays one beat | Accepted |
| [0032](0032-pipeline-layer-and-analyze-endpoint.md) | `engine/pipeline.py` layer and the `POST /analyze` endpoint | Accepted |
| [0033](0033-web-player-timeline.md) | Web player: horizontal timeline, frame-rate sync, Detailed view, dev proxy | Accepted |
| [0034](0034-look-ahead-view.md) | Look-ahead view: current + next three chords, countdown in seconds | Accepted |
| [0035](0035-loop-a-b-and-chord-range.md) | Looping: A–B snapped to chord changes, and "section" as a chord range for now | Accepted; no click-to-seek superseded by 0046 |
| [0036](0036-slow-down.md) | Slow-down: three preset speeds, pitch kept, countdown in real seconds | Accepted |
| [0037](0037-simple-view-in-analysis.md) | Simple/Detailed toggle: both views in one Analysis, opening in Simple | Accepted |
| [0038](0038-player-layout.md) | Player layout: a playback row, then one chord panel | Accepted |
| [0039](0039-downsampler.md) | Downsampler: our own windowed-sinc resampler, allocation-free; capture wiring in 3.1b | Accepted |
| [0040](0040-mic-capture.md) | Mic capture: Record beside the file picker, measured rate, playback after Stop | Accepted |
| [0041](0041-ws-protocol-v1.md) | WebSocket protocol v1: one recording per connection into an AudioBuffer | Accepted |
| [0042](0042-progressive-reanalysis.md) | Progressive re-analysis: whole-buffer passes, a commit line 10 s back, protocol v2 | Accepted |
| [0043](0043-live-chart-on-the-page.md) | The live chart on the page: a progress view, then the recording becomes the song | Accepted |
| [0044](0044-server-status.md) | Server status: shown only when offline, and blocking failures before they happen | Accepted |
| [0045](0045-section-detection.md) | Repeated sections from the Simple chart, carried in `Analysis` (contract v3) | Accepted |
| [0046](0046-section-lane.md) | Section lane on the timeline; clicking a chord or section loops it and jumps there | Accepted |
| [0047](0047-timeline-follow-pauses-on-scroll.md) | The timeline stops following the playhead for a moment while you scroll it | Accepted |
| [0048](0048-file-vs-mic-eval.md) | File-vs-mic eval: real recordings, lined up by onsets, scored on the same span | Accepted |
| [0049](0049-library-schema-v1.md) | Library schema v1: only what can't be recomputed | Accepted |
| [0050](0050-repository-layer.md) | Repository layer: a `Library` folder that saves, lists, loads and deletes songs | Accepted |
| [0051](0051-file-hash-not-chromaprint.md) | A file hash recognises a re-uploaded song; Chromaprint is left out | Accepted |
| [0052](0052-save-and-reopen.md) | Save and reopen: every analysed song is saved, and listed on the page | Accepted |
| [0053](0053-rename-songs.md) | Renaming songs, with titles unique ignoring case | Accepted |
| [0054](0054-click-to-correct.md) | Click-to-correct, with the model's top 3 as suggestions | Accepted |
| [0055](0055-fix-report.md) | Fixes feed a report on disagreements, not the accuracy eval | Accepted |
| [0056](0056-server-version-check.md) | Crashes say what happened, and a stale server is named | Accepted |
| [0057](0057-key-detection.md) | Key detection: key stretches that follow key changes, from the chords | Accepted |
| [0058](0058-learned-chord-in-key-model.md) | Keys from a chord-in-key table learned from the Beatles, not note templates | Accepted |
| [0059](0059-roman-numerals.md) | Roman numerals and key-aware spelling, from our own rules, per chord | Accepted |
| [0060](0060-pattern-matcher.md) | Pattern matcher: nine named progressions, matched on degree and triad | Accepted |
| [0061](0061-fixed-explanations.md) | Fixed explanations of the named progressions; the LLM explainer waits | Accepted |
| [0062](0062-theory-panel.md) | The theory panel: a Theory switch, a pattern lane and an explanation card | Accepted |
| [0063](0063-mic-tone-correction.md) | A mic recording's tone is corrected before the model hears it | Accepted |
| [0064](0064-wider-accuracy-checks.md) | Two wider accuracy checks: 100 unseen songs, and two experts' rock analyses | Accepted |
| [0065](0065-one-numeral-per-chromatic-step.md) | A chromatic step has one numeral, the same in every key | Accepted |
| [0066](0066-readable-and-easy-to-hit.md) | The page is readable at a glance, easy to hit, and says what it's doing | Accepted |
| [0067](0067-keyboard-and-screen-readers.md) | The page works from the keyboard, and Space plays | Accepted |
| [0068](0068-publish-a-cleaned-copy.md) | Publish a cleaned copy of the repo, under MIT | Accepted |

0001–0015 were seeded in task 0.3 from the product-decisions interview that produced
the original roadmap, so that reasoning isn't lost to history. 0016–0068 record
decisions made live during tasks 0.1–6.5, where implementation surfaced a choice the
roadmap hadn't anticipated.
