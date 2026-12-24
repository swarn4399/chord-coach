# 0057. Key detection: key stretches that follow key changes, from the chords

**Status:** Accepted; the note templates were replaced by a learned chord-in-key table
in task 5.1c (ADR-0058). Stretches, the contract and the page stand.
**Date:** 2026-12-23

## Context

Slice 5 explains the chords in terms of the song's key (ADR-0007): Roman numerals (5.2)
are chord-against-key. Task 5.1 detects the key. `engine/theory` was empty. The eval set
had only chord annotations, but Isophonics also publishes key annotations: 179 Beatles,
20 Queen and 7 Carole King songs.

5.1 was first built with one main key per song, with key changes left for a task 5.1b.
That version's eval showed key changes are common: 21 of 179 Beatles songs change key
(14 for a third or more of the song), 12 of 20 Queen songs and 5 of 7 Carole King songs.
It also showed songs that change key scoring far below the rest (0.642 against 0.867).
The user decided on 2026-12-23 that one key is wrong for those songs, so 5.1b was folded
into 5.1 before anything was committed.

## Decision

Decided with the user on 2026-12-22 and 2026-12-23:

- **From the chord chart, not the audio.** `engine.theory.key` works from each chord's
  notes, weighted by how long they sound. It stays pure, follows the user's fixes, and
  agrees with the chords 5.2 labels. Trained audio models (madmom's CNN) lead the MIREX
  key benchmarks, but they need a dependency, can't live in `theory`, and ignore fixes.
- **Key stretches, chord by chord:**
  1. Local fit: for each chord, the chords within a window of time around its middle
     give a 12-note profile, correlated with all 24 major and minor keys' templates
     (the Krumhansl-Schmuckler method).
  2. Best path: one key per chord, maximising the summed fit (each chord's weighted by
     its length) minus a penalty per key change. Viterbi finds it exactly.
  3. Neighbouring chords in the same key merge into a stretch.

  The settings are a `KeyDetector(template, window, change_penalty)`; `find_keys` takes
  timed note sets so the eval can feed it annotated chords, and `detect_keys` wraps it
  for a chart. Window infinite and penalty infinite is exactly one key per song.
- **Chord notes come from `engine/theory/chords.py`'s `QUALITY_INTERVALS`**, the notes of
  each of the 22 qualities (Harte shorthands). `theory` can't import `analysis`, so
  `tests/theory/test_chords.py` fails if its qualities ever differ from
  `vocab.QUALITIES`. `core` holds contracts, not music theory, and music21 would be a
  large dependency for 22 lines. 5.2 may revisit that if it brings music21 in. The bass
  of a slash chord counts like any other note.
- **`Analysis.keys: tuple[KeyStretch, ...]`**, with `KeyStretch {start_time, end_time,
  key}` and `Key {tonic_pitch_class, mode: "major" | "minor"}`: contract v4 -> v5.
  Stretches are time-ordered and back to back, from the first chord to the end of the
  last. Derived like `sections`: worked out when a song is analysed, opened (from the
  chords with fixes applied, so a fix can change them) or finished recording, never
  stored; empty on a live chart and when there are no chords. Computed from the Detailed
  view, whose extensions carry real key information. Rejected: a key on each
  `ChordEvent` (changes a type every chord path touches, and repeats the key dozens of
  times), keeping a main `key` beside `keys` (the same fact twice), and change points
  without end times (every reader would work the ends out).
- **The page:** the panel's header shows the key at the playhead ("Key: A minor"), the
  first stretch's before it starts. The timeline marks each change with a dashed line
  labelled "→ C major", so a change can be seen coming; a song in one key looks as it
  did. Keys are spelled with sharps, like the chords, until 5.2. Rejected: a key lane
  like the section lane (a full row on every song, most of which never change key), and
  the key on every chord block.
- **The settings were picked by measuring.** `make eval-key` (eval/key.py) scores a
  song by `mir_eval.key`'s weighted score (1 for the right key; 0.5 a fifth above, 0.3
  the relative, 0.2 the parallel key) averaged over its annotated time, next to the
  share of time in exactly the right key. All 60 combinations of 3 published templates
  (Krumhansl-Kessler, Temperley, Albrecht-Shanahan), 4 windows (8, 15, 30, 60 s) and 5
  change penalties (1, 2, 4, 8, 16) were tuned on the Beatles. The winner scores best
  among those finding at most 1.5 times the annotated key changes: a time score barely
  notices brief wrong keys, so flicker would otherwise win. Queen and Carole King check
  it, unused for picking; a near-tie goes to the steadier setting, agreed beforehand so
  the check set doesn't become a second tuning set.

  | Detector | Beatles (172) | exact | changes found / annotated | Check (27) | exact |
  |---|---|---|---|---|---|
  | **Albrecht-Shanahan, 30 s, penalty 8 (shipped)** | **0.806** | **0.768** | 17 / 105 | 0.823 | 0.788 |
  | Albrecht-Shanahan, 8 s, penalty 8 | 0.806 | 0.768 | 23 / 105 | 0.846 | 0.819 |
  | Krumhansl-Kessler, 8 s, penalty 16 (its best) | 0.797 | 0.728 | 14 / 105 | 0.817 | 0.773 |
  | Krumhansl-Kessler, one key per song | 0.799 | 0.739 | 0 / 105 | 0.770 | 0.719 |
  | Albrecht-Shanahan, one key per song | 0.788 | 0.749 | 0 / 105 | 0.764 | 0.724 |

  The two Albrecht-Shanahan settings tie on the Beatles; the 30 s window was kept, as
  agreed. The 8 s one does better on the check set, by about 0.6 of one song's score.
  Following key changes gains a little on the Beatles and more on the check set, where
  key changes are common. The change-count limit only ruled out obvious flicker; the
  shipped detector finds far fewer changes than are annotated, catching long modulations
  and missing short ones. Across all 199 scored songs, the 38 that change key score
  0.673 (exact 0.587) against 0.577 (0.489) with Krumhansl-Kessler's one key per song;
  the 161 in one key score 0.841 against 0.847, the cost of 7 wrong changes among them.

  The full chain on `make eval`'s 10 songs (BTC's chords from audio, then keys) scores
  0.940, the same as from those songs' annotated chords: BTC's mistakes didn't cost a
  key. Michelle stays F minor throughout (0.578).
- **A baseline gate**, like `make eval`: eval/baseline-key.json holds the shipped
  detector's four scores (Beatles, check, chain, songs that change key), and
  `make eval-key` fails if one drops more than 0.005. `make eval-key-baseline` rewrites
  it. Like `make eval`, it isn't part of `make check`: it needs the fetched annotations
  and the user's audio.
- **`make fetch-eval-annotations` fetches all three Isophonics archives** (each pinned
  by SHA-256) and extracts every chord and key annotation.

Two choices made during the build, approved by the user on 2026-12-23:

- **The annotated chords are read with `mir_eval.chord.encode`, not the vocab.** The
  vocab can't read 4.5% of the annotated playing time, and the gaps are lopsided: it
  doesn't know the roots Db and Gb at all, so a song in Db would lose its own tonic chord.
  mir_eval reads every valid Harte label with its exact notes. Only 0.4% of the time
  fails to read (mostly the non-Harte `D:6`); that's skipped, and the report says how
  much.
- **Time annotated in a mode isn't scored.** The detector answers only major or minor,
  and `mir_eval.key` can't score modes; mapping them (mixolydian to major, dorian to
  minor) would grade against answers the annotators didn't give. Seven Beatles songs are
  wholly modal and drop out, listed by name: P.S. I Love You (D aeolian), You've Got to
  Hide Your Love Away, Baby You're a Rich Man (G mixolydian), Fixing a Hole (F dorian),
  Within You Without You (C# "modal"), Dear Prudence (D mixolydian) and Get Back (A
  mixolydian). One song annotated in Cb is read as B, the same pitch.

## Known limits

- **Parallel major and minor in one song.** Michelle's annotations switch between F
  minor and F major every 10-20 s; its F major parts lean on borrowed minor chords (Bbm),
  so by their notes they look like F minor. None of the 60 settings changes that (best
  0.578). Task 5.1c tries a major/minor cue from the tonic chord's own quality.
- **Annotation errors score 0 whatever the detector does.** Yellow Submarine's chords
  are annotated in F# (the recording's pitch) but its key in G; Doctor Robert's chords
  are in A but its key in B.
- **A fifth below scores 0.** `mir_eval.key` gives 0.5 only for a fifth above, so songs
  heard a fifth low (Drive My Car: D, found G; mixolydian-flavoured songs like Another
  Girl) score as wrong as any other miss.

## Alternatives considered

- **Key from the audio's chroma, or a trained audio model:** see above. Kept as the
  fallback if the chord-based scores had been weak.
- **One main key per song:** 5.1's first version; replaced, see Context. It stays in the
  eval as the comparison row.
- **Splitting by detected sections and giving each a key:** sections of 8-16 chords
  give shaky keys, and a change rarely falls exactly on a section boundary.
- **Learning the change probabilities (an HMM fitted to the annotations):** only 21
  Beatles songs change key, too few to learn from; it comes down to the same grid.
- **Tuning on all three artists with cross-validation:** unstable folds with this few
  key-changing songs, and no clean held-out check.
- **A window counted in chords or bars:** chords per bar vary a lot between songs, and
  bar positions aren't reliable yet.
- **A separate `GET /songs/{id}/key` route, or computing keys on the page:** a second
  request or a second path for recordings, or music logic in TypeScript untested by the
  eval, against ADR-0037's "the rules live only in Python".

## Consequences

- A stale server shows 4.7's restart line (contract v5).
- 5.2 spells chord roots and labels Roman numerals against the stretch each chord is in.
- The detector misses short modulations; a lower penalty catches more of them but
  flickers on songs that don't change key. 5.1c and any later tuning start from the
  baseline gate.
