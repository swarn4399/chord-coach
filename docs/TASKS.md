# Task board

The single source of truth for what's done and what's next. One task at a time
(CLAUDE.md Workflow rules); each task ends with a green `make check` plus its stated
gate. 🎧 = needs the user's listening/musical sign-off before the task can close.

Status legend: ✅ done · 🔜 in progress · ⬜ not started

## Slice 0: Foundation

No features. This is what prevents later refactors.

- [x] **0.1** Repo, `uv init` (py 3.11, `uv.lock`), pyproject, Vite app, Makefile,
  pre-commit, CI (`uv sync --locked`).
  *Gate:* CI green on an empty test, and a fresh clone + `uv sync --locked`
  reproduces the env. ✅ — [CI run](https://github.com/swarn4399/chord-coach/actions/runs/48442083346),
  fresh-clone `make check` verified cold.
- [x] **0.2** CLAUDE.md + import-linter contracts.
  *Gate:* a deliberate boundary violation fails `make check`. ✅ — verified by hand
  (`engine.core` importing `engine.server` failed the `boundaries` target with the
  exact violating line named, then reverted). See [0018](decisions/0018-engine-package-layout.md).
- [x] **0.3** ADR template + seed ADRs 0001–0015, TASKS.md.
  *Gate:* index lists all ADRs. ✅ — [CI run](https://github.com/swarn4399/chord-coach/actions/runs/48448917984),
  see [decisions/README.md](decisions/README.md).
- [x] **0.4** Hooks (decision + progress) with tests. Review pstack-claude and adopt
  selected skills.
  *Gate:* hook tests pass, and a dry-run session produces a progress file and an ADR
  reminder. ✅ — 17 tests in `tests/hooks/`; dry run against this repo produced
  `docs/progress/2026-12-09.md` and the exact ADR-reminder JSON. See
  [0019](decisions/0019-pstack-review.md).
- [x] **0.5** `core/types.py` contracts (§5) + JSON schema export to TS types.
  *Gate:* round-trip test (Python → JSON → TS type-check). ✅ — real pydantic-dumped
  JSON embedded as a TS literal in `generated-fixtures.ts`, type-checked against
  `generated-types.ts` by `tsc`; verified it actually fails on a deliberate mismatch.
  See [0020](decisions/0020-core-contract-types.md).

## Slice 1: File → chart + eval

- [x] **1.1** Vendor BTC, patch for py3.11 (deps added via `uv add`), reproduce its
  demo output on its bundled example.
  *Gate:* output matches the repo's reference labels. ✅ — ran the patched demo on
  the real `example.mp3`; output format matches upstream's documented reference
  exactly, chords are musically coherent (257s, B major/F#7, correct `N` silence at
  both ends). See [`vendor/btc/VENDORED.md`](../vendor/btc/VENDORED.md) and
  [0021](decisions/0021-vendor-btc.md).
- [x] **1.2** `BtcModel(ChordModel)` returns `FrameProbs`.
  *Gate:* unit test on a synthetic C-major/A-minor tone file → correct roots. ✅ —
  passed on a synthetic 24s C-major/A-minor tone (bass note + triad), dominant root
  per half matched. See [0022](decisions/0022-models-layer-not-pure.md) and
  [0023](decisions/0023-btc-model-wrapper.md).
- [x] **1.3** Beat tracking + `segment()` → `ChordEvent[]` (beat-aligned, sub-beat
  passing chords flagged).
  *Gate:* tests on synthetic sequences with a known passing chord. ✅ — a synthetic
  4-chord sequence over a 4-beat grid, with one chord starting mid-beat; segment()
  flagged exactly that one as passing. Beat tracking is librosa-backed, not madmom
  - see the investigation in [0024](decisions/0024-beat-tracking-librosa-not-madmom.md)
  and the segmentation design in [0025](decisions/0025-segment-design.md). Its
  start-on-the-beat passing rule failed on real songs in 1.7 and was replaced by
  "shorter than one beat" ([0030](decisions/0030-passing-means-shorter-than-a-beat.md)).
- [x] **1.4** Simple/Detailed vocabulary reducer.
  *Gate:* table-driven tests (Cmaj9 → Cmaj7, G7/B → G7 …). ✅ — `vocab.simplify()`:
  Simple keeps all 7ths, reduces 6ths/9ths/11ths/13ths, clears slash bass, drops
  passing chords and merges identical neighbours. The gate's original `Cmaj9 → C` was
  superseded by the user's "keep all 7ths" decision. See
  [0026](decisions/0026-simple-vocabulary-reducer.md).
- [x] **1.5** `mir_eval` harness + 10 annotated songs + `eval/baseline.json`.
  *Gate:* scores within a reasonable range of BTC's published numbers (no metric more
  than 5 points below the paper's). Baseline committed. ✅ — every metric is above the
  paper's (root 87.3 vs 83.5, majmin 87.7 vs 82.3, mirex 88.3 vs 80.8, sevenths 78.7
  vs 71.8). That's expected, since BTC most likely trained on these songs. A rerun of
  `make eval` against the baseline passes. See [0027](decisions/0027-eval-harness.md).
- [x] **1.6** Chordino baseline model.
  *Gate:* scored by the same harness. ✅ — `make eval MODEL=chordino`: root 81.2,
  majmin 79.8, sevenths 58.0 (BTC: 87.3 / 87.7 / 78.7), recorded in
  `eval/baseline-chordino.json`. Runs via Sonic Annotator plus the Vamp Plugin Pack's
  Chordino (Windows). See [0028](decisions/0028-chordino-baseline.md).
- [x] **1.7** CLI `chord-coach analyze song.mp3`.
  *Gate:* 🎧 the user checks 2 songs by ear. ✅ — checked by ear on two songs outside
  the eval set, 2026-12-10. Song 1: "satisfied", including a fast crescendo. Song 2 (F
  minor): "decent", and "better than before, but not perfect" after two fixes it
  surfaced. Those fixes: passing = shorter than a beat
  ([0030](decisions/0030-passing-means-shorter-than-a-beat.md)), and Simple merges
  same-root 7th flicker ([0031](decisions/0031-simple-merges-seventh-flicker.md)). Known
  gaps: tempo doubling in beat tracking, and sharp-only spelling (noted on 5.2). See
  [0029](decisions/0029-cli-adapter-layer.md).

## Slice 2: Web player

First point it's usable for practice.

- [x] **2.1** FastAPI `/analyze` upload endpoint using the same pipeline.
  *Gate:* API test. ✅ — `tests/server/test_app.py` uploads a wav and gets back a valid
  `Analysis`, and the endpoint rejects an unknown model or a missing file. The CLI and
  server share `engine/pipeline.py`. See
  [0032](decisions/0032-pipeline-layer-and-analyze-endpoint.md).
- [x] **2.2** Audio player + synced chart (timeline only).
  *Gate:* vitest on the time→chord lookup, plus 🎧 sync check. ✅ — the lookup's vitest
  table passes. 🎧 checked by the user playing along on several songs: "quite accurate
  and easy to follow". The basic UI and the many filler chords in the Detailed view were
  both expected. See [0033](decisions/0033-web-player-timeline.md).
- [x] **2.3** Look-ahead view + countdown.
  *Gate:* component tests + 🎧 at 75% speed. ✅ — current + next 3 chords and a seconds
  countdown; the component tests pass. 🎧 checked by the user at 75% speed: "worked well".
  It jumps during short Detailed-view chords, as expected until the Simple toggle (2.6).
  See [0034](decisions/0034-look-ahead-view.md).
- [x] **2.4** Loop (A–B + section).
  *Gate:* component tests + 🎧 at 75% speed. ✅ — A–B buttons snapped to chord changes,
  and "section" as a clicked chord range until 3.4; the component tests pass. 🎧 checked
  by the user at 75% speed: both methods work, and "the looping and jump back work fine".
  At their request, a one-line usage hint was added under the loop buttons. See
  [0035](decisions/0035-loop-a-b-and-chord-range.md).
- [x] **2.5** Slow-down.
  *Gate:* component tests + 🎧 at 75% speed. ✅ — 0.5× / 0.75× / 1× buttons with the
  pitch kept, and the countdown in real seconds; the component tests pass. 🎧 checked by
  the user: "speed works fine at 0.75x". See [0036](decisions/0036-slow-down.md).
- [x] **2.6** Simple/Detailed toggle.
  *Gate:* component tests + 🎧 at 75% speed. ✅ — `Analysis` carries both views (contract
  v2), and the app opens in Simple; the component tests pass. 🎧 checked by the user:
  "it works well". See [0037](decisions/0037-simple-view-in-analysis.md).
- [x] **2.7** UI/UX pass: control layout. Playback row: audio bar + speed. Chord panel:
  Simple/Detailed at its top right, look-ahead, timeline, then the loop buttons and hint.
  *Gate:* component tests on the control layout + 🎧 at 75% speed. ✅ — the layout tests
  pass. 🎧 checked by the user: "layout works well". See
  [0038](decisions/0038-player-layout.md).

## Slice 3: Mic + progressive

- [x] **3.1** Downsampler DSP (streaming resampler to 22.05 kHz mono, allocation-free).
  *Gate:* unit test that resampled sine frequency is preserved. ✅ — 440 Hz and 8 kHz
  sines from 48 kHz and 44.1 kHz stay within 1 Hz; feeding 128-sample blocks gives exactly
  the whole-signal output; a 15 kHz tone ends up at least 40 dB down (measured ~98 dB).
  The worklet itself moved to 3.1b. See [0039](decisions/0039-downsampler.md).
- [x] **3.1b** Mic capture: AudioWorklet processor around the resampler, `getUserMedia`,
  and a Record button, with the chunks received counted on the page.
  *Gate:* browser check that recording yields audio at 22.05 kHz. ✅ — checked by the
  user in Chrome: the measured rate settled at 22,050 Hz and playback sounded fine
  (quieter and grainier than a downloaded MP3, as expected with gain control and noise
  suppression off); the blocked-mic message works. See
  [0040](decisions/0040-mic-capture.md).
- [x] **3.2** WS protocol v1 + ingestion into `AudioBuffer`, with the page streaming
  its recording to it.
  *Gate:* protocol contract test (fake client streams a WAV → server buffer
  identical), plus a Chrome check. ✅ — a 3.25 s float32 sweep-plus-noise WAV streamed
  in 2,205-sample frames arrives sample-for-sample, and every protocol violation gets an
  error and a close. Checked by the user in Chrome: the page's and the server's sample
  counts match; with the server down, Record shows "Couldn't reach the analysis
  server." and never opens the mic; stopping the server mid-recording stops the mic,
  shows "Lost the connection to the analysis server." and keeps playback up to that
  moment. See [0041](decisions/0041-ws-protocol-v1.md).
- [x] **3.3** Progressive re-analysis scheduler + chart stabilization.
  *Gate:* test that already-shown chords flip less than N times on a replayed
  recording. ✅ — N = 1: 90 s of Let It Be replayed through `/record` with real BTC gave
  0 changes to committed chords in both views (37 Detailed and 38 Simple provisional
  changes, which are allowed), and the final chart equals a file analysis. Checked by
  the user in Chrome: Record and Stop work with matching sample counts, `chart` messages
  arrive every ~5 s with `committed_until` rising from 0, and `stopped` carries the
  final chart under the same `song_id`. The page draws the live chart in 3.3b. See
  [0042](decisions/0042-progressive-reanalysis.md).
- [x] **3.3b** The page shows the live chart: provisional chords drawn differently, the
  final chart on Stop, and how a recording shares the panel with a loaded file.
  *Gate:* component tests + a Chrome check. ✅ — the stream client, `RecordControls`,
  `Timeline`, `ChordPanel` and the recording flow through `App` are tested. Checked by
  the user in Chrome with a song played from another device: Record replaces the loaded
  song, chords appear and dashed ones turn solid; after Stop the recording is the song
  and loops at 0.75×; stopping the server mid-recording keeps the last chart with "The
  chart covers the first 30 s." and the dashed-chords note, and the audio plays up to
  the drop. One 61 s recording had no chords in its last 11 s: the model heard none in
  that song's ending (a gap by design, ADR-0025). See
  [0043](decisions/0043-live-chart-on-the-page.md).
- [x] **3.3c** Server status: the page notices when the analysis server is offline, says
  how to start it and disables Record and the file picker until it's back; the
  lost-connection message reads as past and clears when the server returns.
  *Gate:* component tests + a Chrome check (stop and restart `make serve`). ✅ — `/health`,
  the check's timing, `RecordControls` and `App` are tested. Checked by the user in
  Chrome: with the server stopped the offline line shows and Record and the file picker
  are disabled; starting it clears the line and enables both; stopping it mid-recording
  shows the reworded message then the line, and restarting clears both while the
  coverage line stays. See [0044](decisions/0044-server-status.md).
- [x] **3.4** Repeated-section detection.
  *Gate:* synthetic AABA structure detected. ✅ — AABA is found clean and with one wrong
  chord in a repeat; a song with no repeats is one section; when the second half repeats
  the first, the six-times verse wins over the half. Sections ride in `Analysis`
  (contract v3) on finished charts only. On six eval songs the approved "longest first"
  rule picked half-song sections, so the user chose "covers the most of the song", 85%
  and an 8 s minimum from a side-by-side table; the user reviewed the final output. Not
  visible on the page until 3.4b. See [0045](decisions/0045-section-detection.md).
- [x] **3.4b** The page shows the detected sections: a section strip on the chord panel,
  click a section to loop it (through ADR-0035's `Loop`).
  *Gate:* component tests + a Chrome/🎧 check. ✅ — `SectionLane`, the section lookup,
  `loopFromSections`, the `Player` seek and the click-to-loop flow through `App` are
  tested. Checked by the user in Chrome with Let It Be. The check found that a loop
  picked mid-playback didn't loop and froze the chords until pause/play, a bug from 3.2's
  frame loop. Fixed test-first in `24051f7`, and re-checked by the user. See
  [0046](decisions/0046-section-lane.md).
- [x] **3.4c** The timeline stops following the playhead for a moment while you scroll it,
  so you can look ahead during playback (today it pulls the view straight back).
  *Gate:* component tests + a Chrome check. ✅ — the seek and scroll-target checks
  (`follow.ts`) and `Timeline`'s hold, 3 s resume, click and seek resume, and loop-restart
  exception are tested. Checked by the user in Chrome with Let It Be: hand scrolls hold
  the view and it catches up 3 s later; chord or section clicks and seeks follow at once;
  loop restarts leave the view alone. See
  [0047](decisions/0047-timeline-follow-pauses-on-scroll.md).
- [x] **3.5** File-vs-mic eval on 5 songs.
  *Gate:* 🎧 the drop recorded in the progress log. ✅ — `make eval-mic` lines recordings
  saved from the page up with the eval files (onset matching, clarity and halves checks,
  tested on synthetic audio) and scores both on the recorded span. The user recorded
  ISHST, Help!, Yesterday, Something and Let It Be (first 96 s) on a phone speaker into
  the laptop mic: majmin 0.869 → 0.848 (−2.1 points), sevenths 0.790 → 0.637 (−15.2),
  mostly ISHST; Something keeps its 7ths. The clarity threshold became 1.2 after
  measuring (ISHST scores 1.4). Results in the
  [2026-12-18 progress log](progress/2026-12-18.md). See
  [0048](decisions/0048-file-vs-mic-eval.md).

## Slice 4: Library + corrections

- [x] **4.1** `schema.sql`.
  *Gate:* repo layer tests on a temp DB. ✅ — `repo.open_library` applies the schema to a
  new database (four `STRICT` tables: songs, analyses, chord_events, corrections) and
  refuses another schema version; 23 tests on a temporary database cover the tables, the
  version check, foreign keys, cascading deletes, the mic-only audio path, one correction
  per span and the `CHECK` constraints. Frame probabilities aren't stored (reversing part
  of ADR-0008), nor is uploaded audio. See [0049](decisions/0049-library-schema-v1.md).
- [x] **4.2** Repository layer.
  *Gate:* repo layer tests on a temp DB. ✅ — `Library(folder)` saves, lists, loads and
  deletes songs, a connection per operation; load recomputes the Simple view and
  sections, and the analysis comes back equal to the one saved. A mic recording's audio
  file is written with its rows, removed if the insert fails or the song is deleted, and
  never overwritten. 11 tests on a temporary folder. Corrections moved to 4.5. See
  [0050](decisions/0050-repository-layer.md).
- [x] **4.3** File hash: recognise a re-uploaded file (was "fpcalc fingerprint").
  *Gate:* saving a file, then looking up the same bytes, finds the saved song; different
  bytes find nothing; a second save of the same bytes is refused. ✅ Schema v2 adds
  `songs.file_hash` (SHA-256), replacing v1 with no migration; `save_song` always takes
  the audio and hashes it, `Library.find_song(audio)` looks it up. Chromaprint left out:
  it can't match a different performance and is weakest on a mic recording of a speaker.
  See [0051](decisions/0051-file-hash-not-chromaprint.md).
- [x] **4.4** Save/reopen UI.
  *Gate:* persistence test. ✅ An upload is listed and reopens unchanged from a new
  `Library` on the same folder; a re-upload returns the saved chart without running the
  model; a finished recording is saved with playable FLAC; delete removes it. Every
  analysed song is saved as it is analysed, with Discard right after a recording; an
  upload reopens as a chart that asks for its file to play. `/songs` routes, a "Your
  songs" list, the library in `data/`. Test folders became packages so
  `tests/server/conftest.py` could exist. See [0052](decisions/0052-save-and-reopen.md).
- [x] **4.4b** Rename a saved song.
  *Gate:* a renamed song keeps its new title after a restart. ✅ Added on 2026-12-20 after
  trying 4.4: a recording's time-based name (*Recording 20 Dec 2026, 14:05*) is hard to
  tell apart in the list. `Library.rename_song`, `PATCH /songs/{id}`, a Rename button in
  "Your songs" and beside Discard. Titles are unique ignoring case, enforced in
  `repo.py` (no schema change); automatic titles are numbered *(2)*, *(3)*. See
  [0053](decisions/0053-rename-songs.md).
- [x] **4.5** Click-to-correct with top-3.
  *Gate:* persistence test. ✅ A fix is kept after reopening the library and shows in both
  views (`test_repo`, `test_songs`). `segment()` keeps each chord's three likeliest other
  labels (contract v4); schema v3 stores them, with the library's first migration. A fix
  relabels a span of the Detailed chart, and the Simple view is recomputed from it; the
  newest fix replaces any it overlaps, and undo is per fix. "Fix chord" beside the loop
  buttons opens the suggestions, "Other…" (root, then quality) and Undo; a fixed chord
  gets a dot. `make eval` unchanged. See [0054](decisions/0054-click-to-correct.md).
- [x] **4.6** Corrections feed back into the eval set.
  *Gate:* persistence test. ✅ Fixes saved in a library are reported the same after it
  is reopened (`tests/eval/test_corrections.py`). Decided: no checked songs as an answer
  key, which would cost the user 15–30 minutes a song and trust every fix. Instead,
  `make eval-corrections` reports where the user disagreed with the model: how many
  fixes, root vs quality, the most common swaps, and which suggestion (if any) had the
  fix, worked out from the stored suggestions. It only reports, and `make eval` stays
  the only ground truth. See [0055](decisions/0055-fix-report.md).
- [x] **4.7** Polish from using Slices 0–4.
  *Gate:* tests for each part. ✅ (ADR-0056) Added on 2026-12-21 after a look back over the slices:
  - An error boundary on the page, so a drawing error shows "Something went wrong" with
    the error instead of a blank page (4.5's stale-server crash blanked it).
  - The page warns when the server is out of date: `/health` reports a version the page
    checks, saying to restart `make serve`. In 4.5 a server from the day before still held
    port 8000 with old code, and its `--reload` had missed the change.
  - The progress-log hook ends the file with a newline, so `end-of-file-fixer` stops
    failing the first try of every commit.

  Notes, not tasks yet: a "Re-analyse" action for saved songs (songs saved before 4.5
  have no suggestions; what happens to their fixes needs a design), and whether BTC
  suits music beyond the Beatles-only eval set (such as the *pahadi* song in the
  library): `make eval-corrections` after some use will show it, and if it's weak,
  4.6's checked-songs answer key becomes worth the time.

## Slice 5: Theory

- [x] **5.1** Key detection, following key changes.
  *Gate:* pattern tests, and scored on the Isophonics songs that change key. ✅ Hand-made
  progressions in tests/theory/test_key.py, and `make eval-key` against the Isophonics
  key annotations (ADR-0057): key stretches chord by chord, tuned on the Beatles and
  checked on Queen and Carole King. Key changes (planned as 5.1b) were folded in on
  2026-12-23, before 5.1 was committed: 21 of 179 Beatles songs change key, and most
  Queen and Carole King songs do.
- [x] **5.1c** A learned chord-in-key model in place of 5.1's key templates.
  *Gate:* `make eval-key` beats the 5.1 baseline by ADR-0058's rule (check set up at
  least 0.01, cross-validated Beatles score held, nothing else down past 0.005). ✅ Each
  chord scores log P(its type and root above the tonic | mode) from a table learned from
  the Beatles (`make train-key`), scored by 5-fold cross-validation by album (ADR-0058).
  Planned on 2026-12-24 as a tonic-chord major/minor cue for songs like Michelle (whose
  F major/minor switching it still misses); measuring first showed parallel-key errors
  were the smallest group (2.6% of scored time; a fifth away 7.2%, relative 5.4%), so
  the user widened it to a model aimed at all three.
- [x] **5.2** Roman numerals.
  *Gate:* pattern tests. ✅ Each chord gets a numeral against its key stretch, and its
  root spelled for the key (Db/Eb/Bbm in F minor, not C#/D#/A#m, raised in the 1.7
  listening check), from our own rules in `engine/theory/numerals.py` rather than
  music21 (ADR-0059). Applied chords (V7/V, vii°7/ii) are named when the next chord
  confirms them. Contract v6 carries one label per chord of each view; the page shows
  the numeral under each chord name, and the look-ahead marks a key change. The
  spelling rule (fewer accidentals, flats on a tie) was checked against the annotators'
  spellings in the key eval's songs: 1,225 of 1,371 chromatic roots agree.
- [x] **5.3** Pattern matcher (one test file per pattern).
  *Gate:* pattern tests. ✅ Nine named progressions, matched on scale degree and triad in
  the Simple view, from `engine/theory/patterns.py` (ADR-0060). On the 12 songs in
  `eval/data/audio`, 9 have at least one match; on the 10 with annotations, the app's
  chords give 70 passes and the annotators' 66. No contract change: patterns reach the
  page in 5.5.
- [x] **5.4** Fixed explanations of the named progressions.
  *Gate:* every pattern has one, with the right chord and note names in every key. ✅ 11
  texts in `engine/theory/explanations.py`, each a "why it works" and a "listen for"
  (ADR-0061). Planned as an LLM explainer with a cache; on 2026-12-29 the user chose to
  keep it free for now and split the LLM into 5.4b. The texts haven't been read at a
  keyboard yet: 5.5's gate does that.
- [ ] **5.4b** LLM explainer for any short progression, named or not, behind an
  `Explainer` interface + cache, with a fake explainer in tests. Paid, so only when the
  user wants it; what's already decided is in ADR-0061. A free alternative, moved here
  from 5.5: a "copy question" button for a progression with no name, to paste into
  claude.ai.
  *Gate:* cache-hit test. ⬜
- [ ] **5.5** Theory panel: a Theory switch (off at first) for the numerals and a lane of
  named progressions; clicking one loops and explains it (ADR-0062). Contract v7.
  *Gate:* 🎧 the user rates 5 explanations. ⬜ Built 2026-12-29; the rating waits for a
  keyboard.

## Slice 6: Accuracy, polish and going public

Split into five tasks on 2026-12-29. The user asked for everything that needs neither a
keyboard nor listening, with the weight on accuracy and ease of use.

- [x] **6.1** Why I Saw Her Standing There lost its 7ths through the mic (0.908 → 0.496).
  *Gate:* the cause, and mic sevenths at least 0.74 with majmin down by no more than 0.005.
  ✅ The mic loses the bass, and BTC then hears 7ths nobody played. A recording's tone is
  now corrected first (ADR-0063): sevenths 0.637 → 0.784 over the five recordings, majmin
  0.848 → 0.844. Uploads are untouched.
- [x] **6.2** Wider accuracy checks, on music neither BTC nor the key detector learned from.
  *Gate:* both reports run, and what they turn up is fixed or written down. ✅ `make
  eval-rwc`: chords on 100 unseen pop songs, majmin 0.815 against 0.877 on the Beatles,
  sevenths 0.684 against 0.787 (ADR-0064). `make eval-rock`: our keys give two experts'
  tonic 0.888 of the time, they give each other's 0.967. It turned up numerals that changed
  with the key's spelling (♯VI for ♭VII, G♭m for F♯m in A minor), now fixed: 91.2% → 99.5%
  of the chords off the scale match the experts (ADR-0065).
- [x] **6.3** UI/UX: a review against WCAG 2.2 AA and common practice (contrast, keyboard
  use, screen readers, small screens, empty, loading and error states), then the fixes the
  user approves. ✅ 16 fixes in two parts: reading and hitting (a song list that folds away,
  contrast, button sizes, a phone layout, plain messages; ADR-0066), and the keyboard and
  screen readers (Space to play, arrow keys on the timeline, Esc, states; ADR-0067). A real
  phone and a real screen reader are still to be tried.
- [x] **6.4** README results table with its limits, including file vs mic (ADR-0063), and a
  demo GIF. ✅ Led by the 100 unseen songs, with how far songs spread and what isn't tested;
  a 10-second GIF and a still picture of the app playing a tune made for it.
- [ ] **6.5** Go public: a licence, the author's email in the git history, a last safety
  check, then the user's go-ahead. ⬜

Not in this slice:

- **McGill Billboard songs in the chord eval:** ~740 annotated US chart songs, but each
  audio file must be the user's own copy of the exact release (raised in 5.1's design).
- **Hiding more for beginners:** the Theory switch did the main part (ADR-0062). Wait until
  a real beginner gets stuck.

---

## v1 done means

The user learns 3 real songs with it: mic-record → chart within 30 s → fix errors →
loop chorus at 75% → theory panel explains at least one progression.
