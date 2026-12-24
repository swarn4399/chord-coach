# 0058. Keys from a chord-in-key table learned from the Beatles, not note templates

**Status:** Accepted
**Date:** 2026-12-24

## Context

Task 5.1 (ADR-0057) finds key stretches by correlating each chord's local window of
notes with published key templates, then choosing a path with a penalty per key change.
It shipped with Michelle coming out F minor throughout, while its annotations switch
between F minor and F major. Task 5.1c was added to try a major/minor cue for that.

Measuring 5.1's errors first changed the task. As shares of all scored time: the exact
key 76.5%, a fifth away 7.2%, other 8.3%, the relative key 5.4%, and the parallel key
(Michelle's case) 2.6%, the smallest group. Note templates also lose which chords made
the notes: Michelle's F major parts lean on Bbm and Db, so by their notes they look
like F minor. On 2026-12-24 the user chose to replace the templates with a model of how
often each chord appears in each key, aimed at the parallel, relative and fifth-away
errors together, shipping only if it beats the 5.1 baseline.

## Decision

Decided with the user on 2026-12-24:

- **A chord-in-key table.** Each chord scores against each of the 24 keys by its length
  in seconds x log P(its type and its root above the tonic | the key's mode). The same
  best path with a change penalty, and the same stretches, follow. No window: each chord
  scores on its own and the change penalty smooths over time, as in a hidden Markov
  model; a window would count the same evidence twice.
- **Six chord types** (`engine.theory.chords.CHORD_TYPES`), from a chord's root and
  notes: major, minor, dominant 7th (a major 3rd with a flat 7th, whatever else it has),
  diminished, augmented, other. The dominant 7th is kept apart because it points at its
  key (G7 says C). Roots, not notes alone, decide: Dm7 holds an F major triad but is a
  minor chord on D. Rejected: all 22 qualities (most cells nearly empty), major and minor
  only (loses the dominant 7th), the bass note (little key information).
- **Learned from the Beatles annotations, by seconds.** `make train-key`
  (eval/train_key.py) counts the seconds of each type at each root above the annotated
  tonic, over time annotated major or minor (modal time would teach the major table its
  bVII), pooling the 12 tonics. It adds a smoothing constant to every cell, normalises
  each mode and writes rounded log-probabilities to `engine/theory/chord_key_table.py`, a
  generated, committed Python constant: `theory` stays free of I/O (CLAUDE.md), and a
  retrain shows as a readable diff. `make eval-key` fails if that file isn't what
  `make train-key` would write. The minor table learns from 3,252 s against 23,267 s for
  major, which is why smoothing is tuned.
- **Scored by 5-fold cross-validation by album.** A table scored on the songs it learned
  from would grade its own homework. Each Beatles song (including the full chain's 10)
  is scored with a table learned without its album's fold; albums stay whole (they share
  keys and habits), and the White Album's two CDs are one album. Queen and Carole King,
  never learned from, use the table learned from all the Beatles.
- **Tuning:** smoothing x change penalty, picked on the cross-validated Beatles score
  within 1.5 times the annotated key changes, as in ADR-0057; the check set never picks.
- **The ship rule, agreed before running:** the check set must rise by at least 0.01,
  the cross-validated Beatles score must not fall, and no other baseline part may drop
  by more than 0.005. 5.1's Beatles score was picked on the Beatles, so this tilts the
  comparison against the new model.

## The two runs

The first grid (smoothing 0.1, 1, 10 s x penalty 2-64) picked smoothing 10 s, penalty
32: Beatles 0.816, check 0.812. **It failed** the rule on the check set. Its smoothing
was the largest tried, so the range hadn't bracketed the best value; with the user's
approval, one final run, declared in advance and capped at one, added smoothing 30 and
100 s and penalty 24, still picking on the Beatles only.

| Detector | Beatles (CV) | exact | changes found / annotated | Check (27) | exact |
|---|---|---|---|---|---|
| **Learned, smoothing 30 s, penalty 24 (shipped)** | **0.832** | **0.808** | 35 / 105 | **0.845** | **0.815** |
| Learned, smoothing 100 s, penalty 24 | 0.831 | 0.804 | 24 / 105 | 0.832 | 0.793 |
| Learned, smoothing 30 s, penalty 16 | 0.830 | 0.807 | 59 / 105 | 0.853 | 0.825 |
| Learned, smoothing 10 s, penalty 32 (first run's pick) | 0.816 | 0.787 | 20 / 105 | 0.812 | 0.772 |
| 5.1: Albrecht-Shanahan, 30 s window, penalty 8 | 0.806 | 0.768 | 17 / 105 | 0.823 | 0.788 |

Both settings of the winner are now inside the range. Against the 5.1 baseline: Beatles
0.806 -> 0.832, check 0.823 -> 0.845, the full chain (BTC's chords from audio, 10 songs)
0.940 -> 0.945, songs that change key 0.673 -> 0.739. It passes on every part.

Where the time goes, all 199 scored songs, 5.1 -> learned: exact 76.5% -> 80.3%, a fifth
away 7.2% -> 5.4%, relative 5.4% -> 3.9%, parallel 2.6% -> 1.3%, other 8.3% -> 9.1%.

## Known limits

- **Michelle is still F minor throughout** (0.578). Its F major stretches (12-25 s) are
  too short to beat the change penalty even where the table prefers F major.
- **"Other" errors grew slightly** (8.3% -> 9.1%): keys that are none of the named
  relations, or time no stretch covers.
- **Learned from one band.** The check set guards against Beatles habits, but with 27
  songs it can't separate close settings. Slice 6's Billboard note (more annotated
  songs) is the next step for the minor table and the check set alike.
- Annotation errors (ADR-0057) still score 0 whatever the detector does.

## Alternatives considered

- **A tonic-chord major/minor cue on the templates** (5.1c's first plan): aimed at the
  smallest error group only, and a hand-made patch for information the templates throw
  away; the learned table includes it.
- **Learning key-change probabilities too (a full HMM):** too few key changes (21
  Beatles songs) to learn from; the tuned penalty does the job.
- **Counting chords rather than seconds:** a passing chord would weigh like a held tonic.
- **A prior on mode (major is commoner):** would push songs further towards major.
- **A JSON table, or learning at start-up:** I/O in `theory`, or shipping the annotations.
- **Learning from all three artists:** no clean check set left.
- **Accepting the first run's failure:** the edge-of-range smoothing left it unsettled
  whether the model helps; the one declared extension settled it.

## Consequences

- `engine/theory/key.py` scores chords with the table; 5.1's template code moved to
  eval/key_templates.py as the report's comparison row.
- eval/baseline-key.json now records the learned detector's cross-validated scores.
- Retraining (`make train-key`) changes the table and so the keys: run `make eval-key`
  after it, like `make eval` after a model change.
- 5.2 labels Roman numerals against these stretches.
