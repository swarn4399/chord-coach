# 0063. A mic recording's tone is corrected before the model hears it

**Status:** Accepted
**Date:** 2026-12-29

## Context

Through the mic, I Saw Her Standing There scored 0.496 on sevenths against 0.908 from the
file (ADR-0048). It looked like lost 7ths. It was the opposite: the annotators wrote plain
E, and through the mic BTC heard E7 for 59 seconds of it.

The cause is tone. The user's speaker and laptop mic lose 17-28 dB in that song's lowest
three octaves, and BTC learned from full-sounding files. Volume alone isn't it: raising the
recording to the file's level dropped that song's majmin from 0.920 to 0.624. Giving the
recording the file's own tone brought its sevenths back to 0.904.

## Decision

Decided with the user on 2026-12-29:

- **`correct_tone`, in `engine/analysis/tone.py`,** measures the recording's average level
  around each half octave from C1 to C7 and boosts or cuts it to a typical song's. Pure,
  about half a second for a whole song.
- **Recordings only.** It runs in `pipeline.analyze_samples`, which only recordings use.
  Uploads go through `analyze` as before, so `make eval` can't change.
- **From 20 seconds of sound.** The tone can't be judged from less: from its first 5 s, I
  Saw Her Standing There scored 0.086. A live chart's earlier passes, and a recording that
  ends sooner, are left as they are.
- **Average power, not average decibels,** so quiet gaps hardly count.
- **The typical tone** is the mean `tone_profile` of the seven songs in `eval/data/audio`
  with no mic recording (five Beatles songs, Jo Bheji Thi Duaa and Seed Aurora), so
  `make eval-mic` scores songs it has never seen.
- **Pass marks set before building:** mic sevenths at least 0.74, and majmin down by no more
  than 0.005.

## Results

`make eval-mic`, five recordings weighted by length:

| | File | Mic before | Mic now |
|---|---|---|---|
| sevenths | 0.790 | 0.637 | 0.784 |
| majmin | 0.869 | 0.848 | 0.844 |

| Song | Sevenths before -> now | Majmin before -> now |
|---|---|---|
| I Saw Her Standing There | 0.496 -> 0.895 | 0.920 -> 0.930 |
| Help! | 0.728 -> 0.808 | 0.842 -> 0.817 |
| Yesterday | 0.611 -> 0.676 | 0.813 -> 0.803 |
| Something | 0.679 -> 0.730 | 0.836 -> 0.813 |
| Let It Be | 0.717 -> 0.790 | 0.795 -> 0.843 |

Live charts, from passes at 10, 20, 30, 40 and 50 s and scored on what was committed: mean
sevenths 0.589 -> 0.770, majmin 0.838 -> 0.848. Something's majmin fell the most, 0.844 ->
0.789. Silence and quiet noise still give no chords.

## Known limits

- Five Beatles songs, one room, one speaker, one mic. The approach was also chosen on these
  recordings, so the gain may be a little flattered.
- Three of the five songs lose 0.010-0.025 of majmin.
- A song that is meant to sound thin or bass-heavy is pulled towards the typical tone too.

## Alternatives considered

Scored on the model's inputs, without the beat step (sevenths / majmin; the chosen approach
gets 0.787 / 0.849 there):

- **Averaging the model's output with and without the correction** (0.757 / 0.854): two
  model runs per pass.
- **One fixed boost** (0.790 / 0.847): fits only this speaker, mic and room.
- **Halving or cutting the model's 7th probabilities** (up to 0.775 / 0.849): hides real
  7ths too.
- **Matching the range between loud and quiet as well** (0.751 / 0.824): worse.
- **Retraining BTC on mic sound:** needs a lot of annotated audio and a GPU.
