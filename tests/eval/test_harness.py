"""The eval harness's scoring, on hand-built events and references (no audio, no model)."""

from __future__ import annotations

import numpy as np
import pytest

from engine.core.types import ChordEvent
from eval.harness import (
    METRICS,
    crop,
    regressions,
    score_song,
    to_labeled_intervals,
    weighted_mean,
)


def _event(start: float, end: float, root: int, quality: str) -> ChordEvent:
    return ChordEvent(start_time=start, end_time=end, root_pitch_class=root, quality=quality)


def test_gaps_between_events_become_no_chord() -> None:
    events = [_event(0.5, 2.0, 0, "maj"), _event(3.0, 4.0, 7, "7")]

    intervals, labels = to_labeled_intervals(events)

    assert intervals.tolist() == [[0.0, 0.5], [0.5, 2.0], [2.0, 3.0], [3.0, 4.0]]
    assert labels == ["N", "C:maj", "N", "G:7"]


def test_a_perfect_estimate_scores_one_on_every_metric() -> None:
    ref_intervals = np.array([[0.0, 2.0], [2.0, 4.0]])
    ref_labels = ["C", "A:min7"]
    events = [_event(0.0, 2.0, 0, "maj"), _event(2.0, 4.0, 9, "min7")]

    scores = score_song(events, ref_intervals, ref_labels)

    assert scores == dict.fromkeys(METRICS, 1.0)


def test_a_wrong_root_for_half_the_song_halves_root_accuracy() -> None:
    ref_intervals = np.array([[0.0, 2.0], [2.0, 4.0]])
    events = [_event(0.0, 2.0, 0, "maj"), _event(2.0, 4.0, 2, "maj")]

    scores = score_song(events, ref_intervals, ["C", "G"])

    assert scores["root"] == pytest.approx(0.5)


def test_weighted_mean_weights_songs_by_duration() -> None:
    short = dict.fromkeys(METRICS, 1.0)
    long = dict.fromkeys(METRICS, 0.0)

    mean = weighted_mean([(100.0, short), (300.0, long)])

    assert mean["root"] == pytest.approx(0.25)


def test_regressions_only_flags_drops_beyond_tolerance() -> None:
    baseline = dict.fromkeys(METRICS, 0.8)
    scores = dict(baseline, root=0.796, mirex=0.79)

    assert regressions(scores, baseline, tolerance=0.005) == ["mirex"]


def test_crop_keeps_only_the_span_cutting_the_intervals_at_its_edges() -> None:
    intervals = np.array([[0.0, 2.0], [2.0, 4.0], [4.0, 6.0], [6.0, 8.0]])

    cropped, labels = crop(intervals, ["C", "F", "G", "A"], 3.0, 5.5)

    assert cropped.tolist() == [[3.0, 4.0], [4.0, 5.5]]
    assert labels == ["F", "G"]
