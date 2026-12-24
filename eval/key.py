"""`make eval-key` / `make eval-key-baseline`: score key detection (ADR-0057, ADR-0058).

A song's score is `mir_eval.key`'s weighted score (1 for the right key, partial credit
for a fifth above, the relative or the parallel key) averaged over its annotated time,
next to the share of that time in exactly the right key. A set's score is the mean over
its songs. Time annotated in a mode (A mixolydian), or as silence, isn't scored.

The chord-in-key table is learned from the Beatles, so a Beatles song is always scored
with a table learned without its album's fold (5-fold cross-validation by album);
Queen and Carole King, never learned from, use the table learned from all the Beatles.

1. Tuning: every smoothing x change penalty. The winner scores best on the Beatles
   among those finding at most `CHANGE_LIMIT` times the annotated key changes; Queen
   and Carole King check it.
2. The full chain on `make eval`'s 10 songs: BTC's chords from your audio, then keys.
3. The shipped detector against 5.1's (eval/key_templates.py): each baseline part, and
   where the errors fall.
4. Whether the tuning winner is the shipped setting, and if not, whether it would ship
   by ADR-0058's rule.

`make eval-key` fails if a score of the shipped detector drops more than `TOLERANCE`
below eval/baseline-key.json (CLAUDE.md: no silent accuracy regressions), or if the
committed table (engine/theory/chord_key_table.py) isn't what `make train-key` would
write; `make eval-key-baseline` rewrites the baseline.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

import mir_eval
import numpy as np

from engine.analysis.segment import segment
from engine.core.types import Key, KeyStretch
from engine.models.registry import load_model
from engine.theory import chord_key_table
from engine.theory.key import (
    DEFAULT_DETECTOR,
    ChordKeyTable,
    NoteSpan,
    key_path,
    note_spans,
    table_scores,
)
from eval import key_templates
from eval.key_annotations import AnnotatedSong, load_songs
from eval.songs import AUDIO_DIR, EVAL_DIR, SONGS
from eval.train_key import SMOOTHING_SECONDS, TRAINED_ON, Counts, count_seconds, learn_table

BASELINE_PATH: Final = EVAL_DIR / "baseline-key.json"
TOLERANCE: Final = 0.005
SHIP_MARGIN: Final = 0.01  # the check set must rise at least this much (ADR-0058)
CHANGE_LIMIT: Final = 1.5
FOLDS: Final = 5
SMOOTHINGS: Final = (0.1, 1.0, 10.0, 30.0, 100.0)
CHANGE_PENALTIES: Final = (2.0, 4.0, 8.0, 16.0, 24.0, 32.0, 64.0)

_NOTE_NAMES: Final = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")

Found = list[tuple[KeyStretch, ...]]  # one entry per song, in the songs' order
Chain = list[tuple[int, list[NoteSpan]]]  # an eval song's index, and BTC's chords for it


@dataclass(frozen=True)
class SetScore:
    score: float  # mean weighted score
    exact: float  # mean share of time in exactly the right key
    changes: int  # key changes found
    annotated_changes: int


@dataclass(frozen=True)
class Candidate:
    smoothing: float  # seconds added to every cell of the table
    change_penalty: float  # in log P x seconds


SHIPPED: Final = Candidate(SMOOTHING_SECONDS, DEFAULT_DETECTOR.change_penalty)


def key_name(key: Key | None) -> str:
    """mir_eval's spelling: "A minor"; "none" when there was no key."""
    return f"{_NOTE_NAMES[key.tonic_pitch_class]} {key.mode}" if key else "none"


def time_score(song: AnnotatedSong, found: Sequence[KeyStretch]) -> tuple[float, float, float]:
    """The weighted score and exact share over the song's scored time, and that time.

    Annotated time no found stretch covers scores 0.
    """
    weighted = exact = scored = 0.0
    for annotated, stretch, overlap in _overlaps(song, found):
        if stretch is None:
            scored += overlap
            continue
        reference, estimate = key_name(annotated), key_name(stretch.key)
        weighted += overlap * float(mir_eval.key.weighted_score(reference, estimate))
        exact += overlap * (annotated == stretch.key)
    if not scored:
        return 0.0, 0.0, 0.0
    return weighted / scored, exact / scored, scored


def set_score(songs: Sequence[AnnotatedSong], found: Found) -> SetScore:
    """Keys found for songs with scored time, against their annotations."""
    scores = [time_score(song, keys) for song, keys in zip(songs, found, strict=True)]
    return SetScore(
        score=sum(score for score, _, _ in scores) / len(scores),
        exact=sum(exact for _, exact, _ in scores) / len(scores),
        changes=sum(max(len(keys) - 1, 0) for keys in found),
        annotated_changes=sum(song.changes for song in songs),
    )


def error_kind(reference: Key, estimate: Key) -> str:
    """How a found key relates to the annotated one."""
    if reference == estimate:
        return "exact"
    if reference.tonic_pitch_class == estimate.tonic_pitch_class:
        return "parallel"
    relative = 3 if reference.mode == "minor" else -3
    if (reference.tonic_pitch_class + relative) % 12 == estimate.tonic_pitch_class:
        return "relative" if reference.mode != estimate.mode else "other"
    fifth = (estimate.tonic_pitch_class - reference.tonic_pitch_class) % 12 in (5, 7)
    return "fifth away" if fifth and reference.mode == estimate.mode else "other"


def error_shares(songs: Sequence[AnnotatedSong], found: Found) -> dict[str, float]:
    """The share of all scored time per `error_kind`; time no key covers is "other"."""
    seconds = dict.fromkeys(("exact", "fifth away", "relative", "parallel", "other"), 0.0)
    total = 0.0
    for song, keys in zip(songs, found, strict=True):
        for annotated, stretch, overlap in _overlaps(song, keys):
            if stretch is None:
                total += overlap
            else:
                seconds[error_kind(annotated, stretch.key)] += overlap
    seconds["other"] += total - sum(seconds.values())
    return {kind: value / total for kind, value in seconds.items()}


def album_folds(songs: Sequence[AnnotatedSong]) -> list[int]:
    """Each song's fold: its album's place in sorted order, modulo `FOLDS`."""
    albums = sorted({song.album for song in songs})
    return [albums.index(song.album) % FOLDS for song in songs]


def song_tables(
    songs: Sequence[AnnotatedSong], counts: dict[int, Counts], smoothing: float
) -> list[ChordKeyTable]:
    """The table each song is scored with: for a song learned from (a key of `counts`),
    one learned without its album's fold; for any other, one learned from all of them.
    """
    learned_from = sorted(counts)
    total = np.sum([counts[i] for i in learned_from], axis=0)
    folds = dict(zip(learned_from, album_folds([songs[i] for i in learned_from]), strict=True))
    by_fold = [
        learn_table(total - sum(counts[i] for i in learned_from if folds[i] == fold), smoothing)
        for fold in range(FOLDS)
    ]
    full = learn_table(total, smoothing)
    return [by_fold[folds[i]] if i in folds else full for i in range(len(songs))]


def learned_keys(
    chords: Sequence[NoteSpan], table: ChordKeyTable, change_penalty: float
) -> tuple[KeyStretch, ...]:
    """The learned model's key stretches."""
    sounding = [chord for chord in chords if chord.notes]
    if not sounding:
        return ()
    return key_path(sounding, table_scores(sounding, table), change_penalty)


def pick(results: dict[Candidate, SetScore]) -> Candidate:
    """The best score among candidates within the change limit."""
    allowed = [
        candidate
        for candidate, result in results.items()
        if result.changes <= CHANGE_LIMIT * result.annotated_changes
    ]
    return max(allowed, key=lambda candidate: results[candidate].score)


def ship_failures(scores: dict[str, float], baseline: dict[str, float]) -> list[str]:
    """Why a candidate may not replace the baseline's detector (ADR-0058); [] ships."""
    failures = []
    if scores["check"] < baseline["check"] + SHIP_MARGIN:
        failures.append(f"check {scores['check']:.3f} < {baseline['check']:.3f} + {SHIP_MARGIN}")
    if scores["beatles"] < baseline["beatles"]:
        failures.append(f"Beatles {scores['beatles']:.3f} < {baseline['beatles']:.3f}")
    return failures + [
        f"{part} {scores[part]:.3f} dropped past the tolerance"
        for part in regressions(scores, baseline, TOLERANCE)
        if part not in ("check", "beatles")
    ]


def regressions(
    scores: dict[str, float], baseline: dict[str, float], tolerance: float
) -> list[str]:
    """The parts whose score fell more than `tolerance` below the baseline."""
    return [part for part in baseline if scores[part] < baseline[part] - tolerance]


def table_is_current(table: ChordKeyTable) -> bool:
    """Whether the committed table matches a freshly learned one."""
    committed = np.array([chord_key_table.MAJOR, chord_key_table.MINOR])
    return bool(np.allclose(committed, np.array([table.major, table.minor]), atol=1e-9))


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
    counts = {i: count_seconds([s]) for i, s in enumerate(songs) if s.artist == TRAINED_ON}
    winner = _tune(songs, counts)
    chain = _btc_chords(songs)
    if chain is None:
        return 1
    shipped = _candidate_keys(songs, counts, SHIPPED)
    scores = _candidate_parts(songs, counts, chain, SHIPPED, shipped)
    before = [key_templates.template_keys(song.chords) for song in songs]
    before_scores = _parts(
        songs, before, chain, lambda _, chords: key_templates.template_keys(chords)
    )
    _compare(songs, shipped, before, scores, before_scores)
    _print_worst(songs, shipped)

    if args.update_baseline:
        baseline = {"detector": _describe(SHIPPED), "scores": scores}
        BASELINE_PATH.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {BASELINE_PATH.name}")
        return 0
    _report_winner(songs, counts, chain, winner)
    current = _check_table(counts)
    return _gate(scores) or (0 if current else 1)


def _overlaps(
    song: AnnotatedSong, found: Sequence[KeyStretch]
) -> list[tuple[Key, KeyStretch | None, float]]:
    """Each scored annotated stretch's seconds (stretch None), then its overlap with each key."""
    pieces: list[tuple[Key, KeyStretch | None, float]] = []
    for annotated in song.stretches:
        if annotated.key is None:
            continue
        pieces.append((annotated.key, None, annotated.end_time - annotated.start_time))
        for stretch in found:
            overlap = min(annotated.end_time, stretch.end_time) - max(
                annotated.start_time, stretch.start_time
            )
            if overlap > 0:
                pieces.append((annotated.key, stretch, overlap))
    return pieces


def _describe(candidate: Candidate) -> str:
    return (
        f"learned, smoothing {candidate.smoothing:g} s, change penalty {candidate.change_penalty:g}"
    )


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


def _candidate_keys(
    songs: Sequence[AnnotatedSong], counts: dict[int, Counts], candidate: Candidate
) -> Found:
    tables = song_tables(songs, counts, candidate.smoothing)
    return [
        learned_keys(song.chords, table, candidate.change_penalty)
        for song, table in zip(songs, tables, strict=True)
    ]


def _tune(songs: Sequence[AnnotatedSong], counts: dict[int, Counts]) -> Candidate:
    """Part 1; returns the winner."""
    picked = sorted(counts)
    checked = [i for i in range(len(songs)) if i not in counts]
    major, minor = np.sum(list(counts.values()), axis=0).sum(axis=(1, 2))
    print(f"1. Tuning, from {major:.0f} s of major and {minor:.0f} s of minor Beatles time")
    columns = f"{'exact':>6} {'changes':>9}"
    print(f"{'candidate':<44} {'Beatles (CV)':>12} {columns}  {'check':>6} {columns}")
    rows = []
    for smoothing in SMOOTHINGS:
        for penalty in CHANGE_PENALTIES:
            candidate = Candidate(smoothing, penalty)
            found = _candidate_keys(songs, counts, candidate)
            beatles = set_score([songs[i] for i in picked], [found[i] for i in picked])
            check = set_score([songs[i] for i in checked], [found[i] for i in checked])
            rows.append((candidate, beatles, check))
    winner = pick({candidate: beatles for candidate, beatles, _ in rows})
    for candidate, beatles, check in sorted(rows, key=lambda row: -row[1].score):
        marks = (" winner" if candidate == winner else "") + (
            " shipped" if candidate == SHIPPED else ""
        )
        _print_row(_describe(candidate), beatles, check, marks)
    print()
    return winner


def _print_row(name: str, beatles: SetScore, check: SetScore, marks: str) -> None:
    over = beatles.changes > CHANGE_LIMIT * beatles.annotated_changes
    print(
        f"{name:<44} {beatles.score:>12.3f} {beatles.exact:>6.3f}"
        f" {beatles.changes:>4}/{beatles.annotated_changes:<4}{'!' if over else ' '}"
        f" {check.score:>6.3f} {check.exact:>6.3f}"
        f" {check.changes:>4}/{check.annotated_changes:<4}{marks}"
    )


def _btc_chords(songs: Sequence[AnnotatedSong]) -> Chain | None:
    """BTC's chords for `make eval`'s songs from your audio; None if audio is missing."""
    missing = [song.id for song in SONGS if song.find_audio() is None]
    if missing:
        print(f"Missing audio in {AUDIO_DIR}: {', '.join(missing)}", file=sys.stderr)
        return None
    index_of = {song.chordlab.resolve(): index for index, song in enumerate(songs)}
    model = load_model("btc")
    chain: Chain = []
    for eval_song in SONGS:
        audio = eval_song.find_audio()
        assert audio is not None
        events = segment(model.predict(audio), beat_times=())
        chain.append((index_of[eval_song.annotation_path.resolve()], note_spans(events)))
    return chain


def _candidate_parts(
    songs: Sequence[AnnotatedSong],
    counts: dict[int, Counts],
    chain: Chain,
    candidate: Candidate,
    found: Found,
) -> dict[str, float]:
    tables = song_tables(songs, counts, candidate.smoothing)
    return _parts(
        songs,
        found,
        chain,
        lambda index, chords: learned_keys(chords, tables[index], candidate.change_penalty),
    )


def _parts(
    songs: Sequence[AnnotatedSong],
    found: Found,
    chain: Chain,
    keys_of: Callable[[int, Sequence[NoteSpan]], tuple[KeyStretch, ...]],
) -> dict[str, float]:
    """The baseline's four scores; `keys_of` finds keys from BTC's chords for the chain."""
    picked = [i for i, song in enumerate(songs) if song.artist == TRAINED_ON]
    checked = [i for i in range(len(songs)) if i not in picked]
    changing = [i for i, song in enumerate(songs) if song.changes]
    chain_scores = [time_score(songs[i], keys_of(i, chords))[0] for i, chords in chain]
    return {
        "beatles": set_score([songs[i] for i in picked], [found[i] for i in picked]).score,
        "check": set_score([songs[i] for i in checked], [found[i] for i in checked]).score,
        "chain": sum(chain_scores) / len(chain_scores),
        "key_changes": set_score([songs[i] for i in changing], [found[i] for i in changing]).score,
    }


def _compare(
    songs: Sequence[AnnotatedSong],
    shipped: Found,
    before: Found,
    scores: dict[str, float],
    before_scores: dict[str, float],
) -> None:
    """Parts 2 and 3: the shipped detector against 5.1's."""
    print(f"2-3. Shipped ({_describe(SHIPPED)}) against {key_templates.DESCRIPTION}")
    print(f"{'part':<14} {'shipped':>8} {'5.1':>8}")
    for part, value in scores.items():
        print(f"{part:<14} {value:>8.3f} {before_scores[part]:>8.3f}")
    print("Share of scored time, all songs:")
    shares = error_shares(songs, shipped), error_shares(songs, before)
    for kind in shares[0]:
        print(f"  {kind:<12} {shares[0][kind]:>8.1%} {shares[1][kind]:>8.1%}")
    for index, song in enumerate(songs):
        if "Michelle" in song.name:
            names = " -> ".join(key_name(stretch.key) for stretch in shipped[index])
            print(f"Michelle, shipped: {names} ({time_score(song, shipped[index])[0]:.3f})")
    print()


def _report_winner(
    songs: Sequence[AnnotatedSong], counts: dict[int, Counts], chain: Chain, winner: Candidate
) -> None:
    """Part 4: is the tuning winner shipped, and would it ship?"""
    if winner == SHIPPED:
        print("4. The tuning winner is the shipped setting.")
        return
    if not BASELINE_PATH.is_file():
        print(f"4. The tuning winner ({_describe(winner)}) isn't shipped; there's no baseline")
        return
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))["scores"]
    found = _candidate_keys(songs, counts, winner)
    failures = ship_failures(_candidate_parts(songs, counts, chain, winner, found), baseline)
    verdict = "would ship" if not failures else "wouldn't ship: " + "; ".join(failures)
    print(f"4. The tuning winner ({_describe(winner)}) isn't shipped; it {verdict}")


def _print_worst(songs: Sequence[AnnotatedSong], found: Found, count: int = 5) -> None:
    values = [time_score(song, keys)[0] for song, keys in zip(songs, found, strict=True)]
    print(f"The {count} worst songs (shipped detector, annotated chords):")
    for value, index in sorted(zip(values, range(len(songs)), strict=True))[:count]:
        song = songs[index]
        annotated = " -> ".join(stretch.label for stretch in song.stretches)
        keys = " -> ".join(key_name(stretch.key) for stretch in found[index])
        print(f"  {value:.2f}  {song.artist} - {song.name}")
        print(f"        annotated {annotated}\n        found     {keys}")
    print()


def _check_table(counts: dict[int, Counts]) -> bool:
    if table_is_current(learn_table(np.sum(list(counts.values()), axis=0), SMOOTHING_SECONDS)):
        return True
    print("engine/theory/chord_key_table.py is stale: run `make train-key`.", file=sys.stderr)
    return False


def _gate(scores: dict[str, float]) -> int:
    """1 if a shipped score regressed past the tolerance, or there's no baseline."""
    if not BASELINE_PATH.is_file():
        print("No baseline yet: run `make eval-key-baseline`.", file=sys.stderr)
        return 1
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    if baseline["detector"] != _describe(SHIPPED):
        print("Baseline was recorded for different detector settings.", file=sys.stderr)
        return 1
    dropped = regressions(scores, baseline["scores"], TOLERANCE)
    for part in dropped:
        was = baseline["scores"][part]
        print(f"REGRESSION {part}: {scores[part]:.3f} < baseline {was:.3f}", file=sys.stderr)
    return 1 if dropped else 0


if __name__ == "__main__":
    raise SystemExit(main())
