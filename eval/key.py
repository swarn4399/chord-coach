"""`make eval-key` / `make eval-key-baseline`: score key detection (ADR-0057).

A song's score is `mir_eval.key`'s weighted score (1 for the right key, partial credit
for a fifth away, the relative or the parallel key) averaged over its annotated time,
next to the share of that time in exactly the right key. A set's score is the mean over
its songs. Time annotated in a mode (A mixolydian), or as silence, isn't scored.

1. Tuning: every template x window x change penalty on the Beatles' annotated chords.
   The winner scores best among those finding at most `CHANGE_LIMIT` times the
   annotated key changes (a time score barely notices brief wrong keys, so flicker
   would otherwise win). Each row also shows Queen and Carole King, the songs it
   wasn't picked on, and one key per song is shown for comparison.
2. The full chain on `make eval`'s 10 songs: BTC's chords from your audio, then keys,
   next to keys from the same songs' annotated chords.
3. The shipped detector on the songs whose key changes, against the rest.

`make eval-key` fails if a score of the shipped detector drops more than `TOLERANCE`
below eval/baseline-key.json (CLAUDE.md: no silent accuracy regressions);
`make eval-key-baseline` rewrites it.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import mir_eval

from engine.analysis.segment import segment
from engine.core.types import Key, KeyStretch
from engine.models.registry import load_model
from engine.theory.key import (
    ALBRECHT_SHANAHAN,
    DEFAULT_DETECTOR,
    KRUMHANSL_KESSLER,
    KeyDetector,
    KeyTemplate,
    detect_keys,
    find_keys,
)
from eval.key_annotations import AnnotatedSong, load_songs
from eval.songs import AUDIO_DIR, EVAL_DIR, SONGS

BASELINE_PATH: Final = EVAL_DIR / "baseline-key.json"
TOLERANCE: Final = 0.005
PICKED_ON: Final = "The Beatles"
CHANGE_LIMIT: Final = 1.5

# Temperley's, from the Kostka-Payne textbook corpus (Music and Probability, 2007).
TEMPERLEY: Final = KeyTemplate(
    "Temperley",
    major=(0.748, 0.060, 0.488, 0.082, 0.670, 0.460, 0.096, 0.715, 0.104, 0.366, 0.057, 0.400),
    minor=(0.712, 0.084, 0.474, 0.618, 0.049, 0.460, 0.105, 0.747, 0.404, 0.067, 0.133, 0.330),
)
TEMPLATES: Final = (KRUMHANSL_KESSLER, TEMPERLEY, ALBRECHT_SHANAHAN)
WINDOWS: Final = (8.0, 15.0, 30.0, 60.0)
CHANGE_PENALTIES: Final = (1.0, 2.0, 4.0, 8.0, 16.0)

_NOTE_NAMES: Final = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")


@dataclass(frozen=True)
class SetScore:
    score: float  # mean weighted score
    exact: float  # mean share of time in exactly the right key
    changes: int  # key changes found
    annotated_changes: int


def key_name(key: Key | None) -> str:
    """mir_eval's spelling: "A minor"; "none" when there was no key."""
    return f"{_NOTE_NAMES[key.tonic_pitch_class]} {key.mode}" if key else "none"


def one_key(template: KeyTemplate) -> KeyDetector:
    """The whole song judges every chord's key, and the key never changes."""
    return KeyDetector(template, window=math.inf, change_penalty=math.inf)


def time_score(song: AnnotatedSong, found: Sequence[KeyStretch]) -> tuple[float, float, float]:
    """The weighted score and exact share over the song's scored time, and that time.

    Annotated time no found stretch covers scores 0.
    """
    weighted = exact = scored = 0.0
    for annotated in song.stretches:
        if annotated.key is None:
            continue
        scored += annotated.end_time - annotated.start_time
        for stretch in found:
            overlap = min(annotated.end_time, stretch.end_time) - max(
                annotated.start_time, stretch.start_time
            )
            if overlap <= 0:
                continue
            reference, estimate = key_name(annotated.key), key_name(stretch.key)
            weighted += overlap * float(mir_eval.key.weighted_score(reference, estimate))
            exact += overlap * (annotated.key == stretch.key)
    if not scored:
        return 0.0, 0.0, 0.0
    return weighted / scored, exact / scored, scored


def set_score(songs: Sequence[AnnotatedSong], detector: KeyDetector) -> SetScore:
    """A detector on the annotated chords of songs with scored time."""
    scores, exacts, changes = [], [], 0
    for song in songs:
        found = find_keys(song.chords, detector)
        weighted, exact, _ = time_score(song, found)
        scores.append(weighted)
        exacts.append(exact)
        changes += max(len(found) - 1, 0)
    return SetScore(
        score=sum(scores) / len(scores),
        exact=sum(exacts) / len(exacts),
        changes=changes,
        annotated_changes=sum(song.changes for song in songs),
    )


def pick(results: dict[KeyDetector, SetScore]) -> KeyDetector:
    """The best score among detectors within the change limit."""
    allowed = [
        detector
        for detector, result in results.items()
        if result.changes <= CHANGE_LIMIT * result.annotated_changes
    ]
    return max(allowed, key=lambda detector: results[detector].score)


def regressions(
    scores: dict[str, float], baseline: dict[str, float], tolerance: float
) -> list[str]:
    """The parts whose score fell more than `tolerance` below the baseline."""
    return [part for part in baseline if scores[part] < baseline[part] - tolerance]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args()

    all_songs = load_songs()
    if not all_songs:
        print("No key annotations: run `make fetch-eval-annotations`.", file=sys.stderr)
        return 1
    songs = [song for song in all_songs if time_score(song, ())[2] > 0]
    _print_set(all_songs, songs)
    scores = _tune(songs)
    chain = _full_chain(songs)
    if chain is None:
        return 1
    scores["chain"] = chain
    scores["key_changes"] = _key_changes(songs)
    _print_worst(songs)

    if args.update_baseline:
        baseline = {"detector": _describe(DEFAULT_DETECTOR), "scores": scores}
        BASELINE_PATH.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {BASELINE_PATH.name}")
        return 0
    return _compare_to_baseline(scores)


def _describe(detector: KeyDetector) -> str:
    template = detector.template.name
    return f"{template}, {detector.window:g} s window, change penalty {detector.change_penalty:g}"


def _print_set(all_songs: Sequence[AnnotatedSong], songs: Sequence[AnnotatedSong]) -> None:
    modal = sorted({s.label for song in all_songs for s in song.stretches if s.key is None})
    left_out = [song for song in all_songs if song not in songs]
    skipped = sum(song.skipped_seconds for song in all_songs)
    total = sum(song.chord_seconds for song in all_songs)
    print(f"{len(all_songs)} annotated songs. Time in a mode isn't scored: {', '.join(modal)}")
    print(f"{len(left_out)} songs are all in a mode, left out:")
    for song in left_out:
        print(f"  {song.artist} - {song.name}")
    print(f"Chord labels mir_eval can't read, skipped: {skipped / total:.1%} of chord time\n")


def _tune(songs: Sequence[AnnotatedSong]) -> dict[str, float]:
    """Part 1; returns the shipped detector's scores on both sets."""
    picked = [song for song in songs if song.artist == PICKED_ON]
    checked = [song for song in songs if song.artist != PICKED_ON]
    grid = [
        KeyDetector(template, window, penalty)
        for template in TEMPLATES
        for window in WINDOWS
        for penalty in CHANGE_PENALTIES
    ]
    on_picked = {detector: set_score(picked, detector) for detector in grid}
    on_checked = {detector: set_score(checked, detector) for detector in grid}
    winner = pick(on_picked)
    print(f"1. Tuning on the annotated chords: Beatles ({len(picked)}), check ({len(checked)})")
    header = f"{'score':>7} {'exact':>6} {'changes':>9}"
    print(f"{'detector':<52} {'Beatles ' + header} {'  check ' + header}")
    ranked = sorted(grid, key=lambda detector: -on_picked[detector].score)
    for detector in ranked:
        _print_row(detector, on_picked[detector], on_checked[detector], winner)
    for template in TEMPLATES:
        detector = one_key(template)
        _print_row(detector, set_score(picked, detector), set_score(checked, detector), winner)
    if winner != DEFAULT_DETECTOR:
        print(f"\nThe winner isn't shipped: theory/key.py ships {_describe(DEFAULT_DETECTOR)}")
    print()
    return {
        "beatles": on_picked[DEFAULT_DETECTOR].score,
        "check": on_checked[DEFAULT_DETECTOR].score,
    }


def _print_row(
    detector: KeyDetector, picked: SetScore, checked: SetScore, winner: KeyDetector
) -> None:
    name = (
        _describe(detector)
        if math.isfinite(detector.window)
        else f"{detector.template.name}, one key per song"
    )
    over = picked.changes > CHANGE_LIMIT * picked.annotated_changes
    marks = (" winner" if detector == winner else "") + (
        " shipped" if detector == DEFAULT_DETECTOR else ""
    )
    print(
        f"{name:<52} {picked.score:>7.3f} {picked.exact:>6.3f}"
        f" {picked.changes:>4}/{picked.annotated_changes:<4}{'!' if over else ' '}"
        f" {checked.score:>5.3f} {checked.exact:>6.3f}"
        f" {checked.changes:>4}/{checked.annotated_changes:<4}{marks}"
    )


def _full_chain(songs: Sequence[AnnotatedSong]) -> float | None:
    """Part 2: the mean score from BTC's chords; None if audio is missing."""
    missing = [song.id for song in SONGS if song.find_audio() is None]
    if missing:
        print(f"Missing audio in {AUDIO_DIR}: {', '.join(missing)}", file=sys.stderr)
        return None
    by_chordlab = {song.chordlab.resolve(): song for song in songs}
    model = load_model("btc")
    print("2. The full chain: audio -> BTC's chords -> keys (shipped detector)")
    print(f"{'song':<36} {'from annotations':>16} {'from BTC':>9}  keys from BTC")
    from_btc, from_annotations = [], []
    for eval_song in SONGS:
        song = by_chordlab[eval_song.annotation_path.resolve()]
        audio = eval_song.find_audio()
        assert audio is not None
        found = detect_keys(segment(model.predict(audio), beat_times=()))
        from_btc.append(time_score(song, found)[0])
        from_annotations.append(time_score(song, find_keys(song.chords))[0])
        names = " -> ".join(key_name(stretch.key) for stretch in found)
        print(f"{eval_song.id:<36} {from_annotations[-1]:>16.3f} {from_btc[-1]:>9.3f}  {names}")
    chain = sum(from_btc) / len(from_btc)
    annotated = sum(from_annotations) / len(from_annotations)
    print(f"Mean score: {chain:.3f} from BTC, {annotated:.3f} from the annotations\n")
    return chain


def _key_changes(songs: Sequence[AnnotatedSong]) -> float:
    """Part 3: the shipped detector on songs that change key, against those that don't."""
    changing = set_score([song for song in songs if song.changes], DEFAULT_DETECTOR)
    steady = set_score([song for song in songs if not song.changes], DEFAULT_DETECTOR)
    print("3. The shipped detector, all artists")
    print(
        f"Songs that change key: {changing.score:.3f} (exact {changing.exact:.3f}),"
        f" {changing.changes} changes found of {changing.annotated_changes}"
    )
    print(
        f"Songs in one key:      {steady.score:.3f} (exact {steady.exact:.3f}),"
        f" {steady.changes} changes found\n"
    )
    return changing.score


def _print_worst(songs: Sequence[AnnotatedSong], count: int = 5) -> None:
    rows = [(time_score(song, find_keys(song.chords))[0], song) for song in songs]
    rows.sort(key=lambda row: (row[0], row[1].artist, row[1].name))
    print(f"The {count} worst songs (shipped detector, annotated chords):")
    for value, song in rows[:count]:
        annotated = " -> ".join(stretch.label for stretch in song.stretches)
        found = " -> ".join(key_name(stretch.key) for stretch in find_keys(song.chords))
        print(f"  {value:.2f}  {song.artist} - {song.name}")
        print(f"        annotated {annotated}\n        found     {found}")


def _compare_to_baseline(scores: dict[str, float]) -> int:
    if not BASELINE_PATH.is_file():
        print("No baseline yet: run `make eval-key-baseline`.", file=sys.stderr)
        return 1
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    if baseline["detector"] != _describe(DEFAULT_DETECTOR):
        print("Baseline was recorded for different detector settings.", file=sys.stderr)
        return 1
    dropped = regressions(scores, baseline["scores"], TOLERANCE)
    for part in dropped:
        was = baseline["scores"][part]
        print(f"REGRESSION {part}: {scores[part]:.3f} < baseline {was:.3f}", file=sys.stderr)
    return 1 if dropped else 0


if __name__ == "__main__":
    raise SystemExit(main())
