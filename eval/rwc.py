"""`make eval-rwc`: BTC's chords on songs it wasn't trained on (ADR-0064).

The 10 songs of `make eval` are by the Beatles, whom BTC was probably trained on, so those
scores may flatter it. This scores the 100 songs of the RWC Popular Music Database the same
way, next to the Beatles baseline.

It only reports: `make eval` is the gate. Takes about five minutes.
"""

from __future__ import annotations

import json
import sys
from math import sqrt
from pathlib import Path
from statistics import stdev
from typing import Final

import mir_eval

from engine.analysis.segment import segment
from engine.models.base import ChordModel
from engine.models.registry import load_model
from eval.fetch_rwc import RWC_DIR, SONG_COUNT
from eval.harness import METRICS, Scores, score_song, weighted_mean
from eval.songs import baseline_path

_WORST: Final = 10


def main() -> int:
    songs = sorted(RWC_DIR.glob("*.wav"))
    if len(songs) != SONG_COUNT:
        print("The RWC songs aren't all there: run `make fetch-rwc`.", file=sys.stderr)
        return 1
    scored: dict[str, tuple[float, Scores]] = {}
    print(f"{'song':<8}" + "".join(f"{metric:>10}" for metric in METRICS))
    model = load_model("btc")
    for song in songs:
        seconds, scores = _score(song, model)
        print(f"{song.stem:<8}" + "".join(f"{scores[metric]:>10.3f}" for metric in METRICS))
        scored[song.stem] = seconds, scores
    _print_report(scored)
    return 0


def standard_error(values: list[float]) -> float:
    """How far the mean of these songs is likely to be from the mean of many more like them."""
    return stdev(values) / sqrt(len(values))


def _score(audio: Path, model: ChordModel) -> tuple[float, Scores]:
    """The song's annotated length and its scores."""
    intervals, labels = mir_eval.io.load_labeled_intervals(str(audio.with_suffix(".lab")))
    # No beat grid, as in `make eval`: beats only decide is_passing, which isn't scored.
    events = segment(model.predict(audio), beat_times=())
    return float(intervals[-1, 1] - intervals[0, 0]), score_song(events, intervals, labels)


def _print_report(scored: dict[str, tuple[float, Scores]]) -> None:
    beatles = json.loads(baseline_path("btc").read_text(encoding="utf-8"))["scores"]
    means = weighted_mean(list(scored.values()))
    print(f"\n{'metric':<10} {'RWC':>7} {'+/-':>6} {'Beatles':>8}")
    for metric in METRICS:
        error = standard_error([scores[metric] for _, scores in scored.values()])
        print(f"{metric:<10} {means[metric]:>7.3f} {error:>6.3f} {beatles[metric]:>8.3f}")
    worst = sorted(scored, key=lambda song: scored[song][1]["majmin"])[:_WORST]
    print("\nLowest majmin: " + ", ".join(f"{s} {scored[s][1]['majmin']:.3f}" for s in worst))


if __name__ == "__main__":
    raise SystemExit(main())
