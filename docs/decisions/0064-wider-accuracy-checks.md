# 0064. Two wider accuracy checks: 100 unseen songs, and two experts' rock analyses

**Status:** Accepted
**Date:** 2026-12-29

## Context

`make eval` scores 10 Beatles songs that BTC was probably trained on (ADR-0027), so its
numbers may flatter it. The key detector learned from the Beatles too (ADR-0058), and the
numerals (ADR-0059) had only been checked by our own tests. Before publishing numbers, both
needed music they hadn't met.

## Decision

Decided with the user on 2026-12-29:

- **`make eval-rwc`: chords on the 100 songs of the RWC Popular Music Database.** Full-band
  songs, not among the datasets BTC's authors list. The audio has been shared since 2026
  (Zenodo, CC BY-NC 4.0) and NYU MARL annotated the chords. Scored exactly as `make eval`.
- **`make eval-rock`: keys and numerals on the Rock Corpus** (de Clercq and Temperley,
  CC BY 4.0). Two authors analysed 200 songs separately; without the 14 by the Beatles, 186
  are left. Our code gets an author's chords, so chord recognition isn't tested. How far the
  authors agree with each other shows what a good score is.
- **Both only report.** `make eval` and `make eval-key` stay the gates. The key detector
  isn't tuned on these songs, which would spoil them as a test.
- **Fetched, never committed** (`make fetch-rwc`, `make fetch-rock-corpus`): RWC is
  non-commercial and the MARL chords state no licence.

## Results

Chords, with the standard error of the 100 songs' mean:

| | RWC, 100 songs | Beatles, 10 songs |
|---|---|---|
| root | 0.830 ± 0.008 | 0.873 |
| majmin | 0.815 ± 0.011 | 0.877 |
| sevenths | 0.684 ± 0.014 | 0.787 |
| tetrads | 0.623 ± 0.015 | 0.757 |

How the 100 songs spread out, each counted once (added 2026-12-31 for the README;
the scores above weigh a song by its length):

| | Mean | Middle half | Lowest | At least 0.7 | Below 0.5 |
|---|---|---|---|---|---|
| majmin | 0.813 | 0.767–0.882 | 0.323 | 91 songs | 3 songs |
| sevenths | 0.682 | 0.602–0.776 | 0.169 | 50 songs | 9 songs |

Three songs score far below the rest on majmin (0.32, 0.42, 0.44). Shifting, transposing and
checking the tuning explain none of it: BTC mishears them.

Keys, as the share of each song's time with the same tonic:

| | |
|---|---|
| The two authors with each other | 0.967 |
| Our detector with an author | 0.888 |

Eight songs share no time at all, among them Smells Like Teen Spirit, London Calling and
Louie Louie. The numerals' results, and the mistake they turned up, are in ADR-0065.

## Known limits

- RWC was recorded for research, mostly in the style of 1990s Japanese pop, with some
  American. It says little about jazz, blues or Indian film music.
- BTC's training list is its authors' word; the songs themselves weren't compared.
- The MARL chords sit about 0.1 s off this audio, which costs up to 0.026 on a song.
- The Rock Corpus doesn't mark major or minor, so only the tonic is compared.
- Zenodo limits a connection to about 0.6 MB/s, so `make fetch-rwc` can take two hours.

## Alternatives considered

- **GuitarSet:** solo guitar excerpts, not songs.
- **McGill Billboard:** its audio can't be shared, so each song would need the user's own
  copy of the exact release.
- **A pass mark for either:** `make eval` already guards against regressions.
