"""Task 1.3's gate: segment() on a synthetic sequence with a known passing chord."""

from __future__ import annotations

import pytest

from engine.analysis.segment import segment
from engine.core.types import FrameProbs

VOCAB = ("C:maj", "F:maj", "G:maj", "N")
FRAME_STEP_S = 0.1


def _one_hot(label: str) -> tuple[float, ...]:
    return tuple(1.0 if v == label else 0.0 for v in VOCAB)


def _build_frame_probs(labels_by_frame: list[str]) -> FrameProbs:
    frame_times = tuple(round(i * FRAME_STEP_S, 2) for i in range(len(labels_by_frame)))
    return FrameProbs(
        model_name="synthetic",
        frame_times=frame_times,
        vocabulary=VOCAB,
        probabilities=tuple(_one_hot(label) for label in labels_by_frame),
    )


def test_segment_flags_a_known_sub_beat_passing_chord() -> None:
    # 0.0-1.0 C:maj (on the beat) | 1.0-1.5 F:maj (on the beat) |
    # 1.5-2.0 G:maj (starts mid-beat - the known passing chord) | 2.0-3.0 C:maj (on the beat)
    labels = (
        ["C:maj"] * 10  # 0.0 .. 0.9
        + ["F:maj"] * 5  # 1.0 .. 1.4
        + ["G:maj"] * 5  # 1.5 .. 1.9
        + ["C:maj"] * 10  # 2.0 .. 2.9
    )
    frame_probs = _build_frame_probs(labels)
    beat_times = (0.0, 1.0, 2.0, 3.0)

    events = segment(frame_probs, beat_times)

    assert len(events) == 4

    first, second, third, fourth = events

    assert (first.start_time, first.end_time) == (0.0, 1.0)
    assert (first.root_pitch_class, first.quality, first.is_passing) == (0, "maj", False)

    assert (second.start_time, second.end_time) == (1.0, 1.5)
    assert (second.root_pitch_class, second.quality, second.is_passing) == (5, "maj", False)

    assert (third.start_time, third.end_time) == (1.5, 2.0)
    assert (third.root_pitch_class, third.quality) == (7, "maj")
    assert third.is_passing is True  # the known passing chord

    assert (fourth.start_time, fourth.end_time) == (2.0, 3.0)
    assert (fourth.root_pitch_class, fourth.quality, fourth.is_passing) == (0, "maj", False)


def test_segment_skips_no_chord_frames() -> None:
    labels = ["N"] * 5 + ["C:maj"] * 5 + ["N"] * 5
    frame_probs = _build_frame_probs(labels)

    events = segment(frame_probs, beat_times=(0.0,))

    assert len(events) == 1
    assert events[0].start_time == 0.5
    assert events[0].end_time == 1.0


def test_segment_with_no_beats_flags_nothing_as_passing() -> None:
    labels = ["C:maj"] * 5 + ["F:maj"] * 5
    frame_probs = _build_frame_probs(labels)

    events = segment(frame_probs, beat_times=())

    assert all(event.is_passing is False for event in events)


def test_segment_averages_confidence_across_a_run() -> None:
    frame_probs = FrameProbs(
        model_name="synthetic",
        frame_times=(0.0, 0.1, 0.2),
        vocabulary=VOCAB,
        probabilities=((0.6, 0.1, 0.1, 0.2), (0.8, 0.0, 0.0, 0.2), (1.0, 0.0, 0.0, 0.0)),
    )

    events = segment(frame_probs, beat_times=(0.0,))

    assert len(events) == 1
    assert events[0].confidence == pytest.approx(0.8)


def test_consecutive_events_meet_exactly_with_a_non_round_frame_step() -> None:
    # BTC's frame step is 10/108 s, which floats can't represent exactly; an event's end
    # must still equal the next event's start, or mir_eval rejects the overlap.
    step = 10 / 108
    # 124 * step + step != 125 * step in floats: the boundary seen on a real song.
    labels = ["C:maj"] * 125 + ["F:maj"] * 10
    frame_probs = FrameProbs(
        model_name="synthetic",
        frame_times=tuple(i * step for i in range(len(labels))),
        vocabulary=VOCAB,
        probabilities=tuple(_one_hot(label) for label in labels),
    )

    events = segment(frame_probs, beat_times=())

    assert [e.end_time for e in events[:-1]] == [e.start_time for e in events[1:]]
