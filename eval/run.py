"""`make eval` / `make eval-baseline`: score a model on the eval set (ADR-0027).

`make eval` fails if any metric drops more than `TOLERANCE` below the model's baseline
(eval/baseline.json for BTC, eval/baseline-<model>.json otherwise; CLAUDE.md's Testing
rules: no silent accuracy regressions). `make eval-baseline` rewrites it.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Final

import mir_eval

from engine.analysis.segment import segment
from engine.models.base import ChordModel
from engine.models.registry import MODEL_NAMES, load_model
from eval.harness import (
    METRICS,
    PUBLISHED_BTC_LARGE_VOCAB,
    Scores,
    regressions,
    score_song,
    weighted_mean,
)
from eval.songs import AUDIO_DIR, SONGS, baseline_path

# 0.5 percentage points: room for float noise across machines, not for a real drop.
TOLERANCE: Final = 0.005


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="btc", choices=MODEL_NAMES)
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args()

    missing = [song for song in SONGS if song.find_audio() is None]
    if missing:
        print(f"Missing audio in {AUDIO_DIR} (any of .flac/.wav/.mp3/.m4a):", file=sys.stderr)
        for song in missing:
            print(f"  {song.id}", file=sys.stderr)
        return 1

    scores = _score_all(load_model(args.model))
    _print_report(scores)

    if args.update_baseline:
        baseline = {"model": args.model, "songs": [s.id for s in SONGS], "scores": scores}
        path = baseline_path(args.model)
        path.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {path.name}")
        return 0
    return _compare_to_baseline(args.model, scores)


def _score_all(model: ChordModel) -> Scores:
    song_scores: list[tuple[float, Scores]] = []
    for song in SONGS:
        audio = song.find_audio()
        assert audio is not None  # checked in main()
        ref_intervals, ref_labels = mir_eval.io.load_labeled_intervals(str(song.annotation_path))
        # No beat grid: beats only decide is_passing, which scoring ignores.
        events = segment(model.predict(audio), beat_times=())
        scores = score_song(events, ref_intervals, ref_labels)
        print(f"{song.id:<36} " + "  ".join(f"{scores[m]:.3f}" for m in METRICS))
        song_scores.append((float(ref_intervals[-1, 1] - ref_intervals[0, 0]), scores))
    return weighted_mean(song_scores)


def _print_report(scores: Scores) -> None:
    print(f"\n{'metric':<10} {'score':>7} {'BTC paper':>10}")
    for metric in METRICS:
        print(f"{metric:<10} {scores[metric]:>7.3f} {PUBLISHED_BTC_LARGE_VOCAB[metric]:>10.3f}")


def _compare_to_baseline(model: str, scores: Scores) -> int:
    baseline = json.loads(baseline_path(model).read_text(encoding="utf-8"))
    if baseline["model"] != model or baseline["songs"] != [s.id for s in SONGS]:
        print("Baseline was recorded for a different model or song set.", file=sys.stderr)
        return 1
    dropped = regressions(scores, baseline["scores"], TOLERANCE)
    for metric in dropped:
        was = baseline["scores"][metric]
        print(f"REGRESSION {metric}: {scores[metric]:.3f} < baseline {was:.3f}", file=sys.stderr)
    return 1 if dropped else 0


if __name__ == "__main__":
    raise SystemExit(main())
