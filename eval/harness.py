"""Pure scoring: a `ChordEvent` sequence against a reference annotation, via mir_eval.

Scores are mir_eval's weighted chord symbol recall (WCSR) for the seven metrics BTC's
paper reports for its large vocabulary, so the numbers are directly comparable.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

import mir_eval
import numpy as np
import numpy.typing as npt

from engine.analysis.vocab import to_harte_label
from engine.core.types import ChordEvent

METRICS: Final = ("root", "thirds", "triads", "sevenths", "tetrads", "majmin", "mirex")

# Park et al., "A Bi-Directional Transformer for Musical Chord Recognition" (ISMIR 2019),
# Table 1: BTC, large vocabulary, 5-fold cross-validation mean.
PUBLISHED_BTC_LARGE_VOCAB: Final[Mapping[str, float]] = {
    "root": 0.835,
    "thirds": 0.808,
    "triads": 0.759,
    "sevenths": 0.718,
    "tetrads": 0.655,
    "majmin": 0.823,
    "mirex": 0.808,
}

Scores = dict[str, float]


def to_labeled_intervals(
    events: Sequence[ChordEvent],
) -> tuple[npt.NDArray[np.float64], list[str]]:
    """Events as mir_eval intervals and labels, with gaps between events filled with "N"."""
    intervals: list[tuple[float, float]] = []
    labels: list[str] = []
    cursor = 0.0
    for event in events:
        if event.start_time > cursor:
            intervals.append((cursor, event.start_time))
            labels.append("N")
        intervals.append((event.start_time, event.end_time))
        labels.append(to_harte_label(event))
        cursor = event.end_time
    return np.array(intervals, dtype=np.float64).reshape(-1, 2), labels


def crop(
    intervals: npt.NDArray[np.float64], labels: Sequence[str], start: float, end: float
) -> tuple[npt.NDArray[np.float64], list[str]]:
    """The labelled intervals cut to `start`-`end`, so two charts are scored on the same span."""
    keep = (intervals[:, 1] > start) & (intervals[:, 0] < end)
    kept = [label for label, kept in zip(labels, keep, strict=True) if kept]
    return np.clip(intervals[keep], start, end), kept


def score_song(
    events: Sequence[ChordEvent],
    ref_intervals: npt.NDArray[np.float64],
    ref_labels: Sequence[str],
) -> Scores:
    return score_intervals(*to_labeled_intervals(events), ref_intervals, ref_labels)


def score_intervals(
    est_intervals: npt.NDArray[np.float64],
    est_labels: Sequence[str],
    ref_intervals: npt.NDArray[np.float64],
    ref_labels: Sequence[str],
) -> Scores:
    scores = mir_eval.chord.evaluate(
        ref_intervals, list(ref_labels), est_intervals, list(est_labels)
    )
    return {metric: float(scores[metric]) for metric in METRICS}


def weighted_mean(song_scores: Sequence[tuple[float, Mapping[str, float]]]) -> Scores:
    """Per-metric mean across songs, weighted by each song's annotated duration."""
    total = sum(duration for duration, _ in song_scores)
    return {
        metric: sum(duration * scores[metric] for duration, scores in song_scores) / total
        for metric in METRICS
    }


def regressions(
    scores: Mapping[str, float], baseline: Mapping[str, float], tolerance: float
) -> list[str]:
    """The metrics that fell more than `tolerance` below the baseline."""
    return [metric for metric in METRICS if scores[metric] < baseline[metric] - tolerance]
