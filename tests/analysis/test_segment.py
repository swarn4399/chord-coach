"""segment(): beat-length passing chords (ADR-0030), "N" gaps, confidence, boundaries."""

from __future__ import annotations

from collections.abc import Sequence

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


def test_segment_flags_a_chord_shorter_than_one_beat_as_passing() -> None:
    # Beats every 1.0s. 0.0-2.0 C:maj (two beats) | 2.0-2.5 G:maj (half a beat - the
    # known passing chord) | 2.5-4.0 F:maj (starts off the beat but lasts 1.5 beats)
    labels = (
        ["C:maj"] * 20  # 0.0 .. 1.9
        + ["G:maj"] * 5  # 2.0 .. 2.4
        + ["F:maj"] * 15  # 2.5 .. 3.9
    )
    frame_probs = _build_frame_probs(labels)
    beat_times = (0.0, 1.0, 2.0, 3.0, 4.0)

    events = segment(frame_probs, beat_times)

    assert [(e.start_time, e.end_time, e.root_pitch_class) for e in events] == [
        (0.0, 2.0, 0),
        (2.0, 2.5, 7),
        (2.5, 4.0, 5),
    ]
    assert [e.is_passing for e in events] == [False, True, False]


def test_a_chord_exactly_one_beat_long_is_not_passing() -> None:
    labels = ["C:maj"] * 10 + ["F:maj"] * 10 + ["C:maj"] * 10
    frame_probs = _build_frame_probs(labels)

    events = segment(frame_probs, beat_times=(0.0, 1.0, 2.0, 3.0))

    assert [e.is_passing for e in events] == [False, False, False]


def test_segment_skips_no_chord_frames() -> None:
    labels = ["N"] * 5 + ["C:maj"] * 5 + ["N"] * 5
    frame_probs = _build_frame_probs(labels)

    events = segment(frame_probs, beat_times=(0.0,))

    assert len(events) == 1
    assert events[0].start_time == 0.5
    assert events[0].end_time == 1.0


@pytest.mark.parametrize("beat_times", [(), (0.0,)])
def test_segment_without_a_beat_period_flags_nothing_as_passing(
    beat_times: tuple[float, ...],
) -> None:
    labels = ["C:maj"] * 5 + ["F:maj"] * 2
    frame_probs = _build_frame_probs(labels)

    events = segment(frame_probs, beat_times)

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


ALT_VOCAB = ("C:maj", "A:min", "A:min/C", "F:maj", "G:maj", "E:min", "N")


def _alt_frame_probs(rows: Sequence[tuple[float, ...]]) -> FrameProbs:
    return FrameProbs(
        model_name="synthetic",
        frame_times=tuple(round(i * FRAME_STEP_S, 2) for i in range(len(rows))),
        vocabulary=ALT_VOCAB,
        probabilities=tuple(rows),
    )


def test_a_chord_keeps_its_three_likeliest_other_labels_by_mean_probability() -> None:
    # C wins both frames. F leads frame 1 and Am frame 2, but over both F averages 0.25,
    # Am 0.2, G 0.1 and Em 0.05: Em is fourth, so it is dropped.
    rows = [
        (0.4, 0.1, 0.0, 0.3, 0.2, 0.0, 0.0),
        (0.4, 0.3, 0.0, 0.2, 0.0, 0.1, 0.0),
    ]

    (event,) = segment(_alt_frame_probs(rows), beat_times=())

    assert [(a.root_pitch_class, a.quality) for a in event.alternatives] == [
        (5, "maj"),
        (9, "min"),
        (7, "maj"),
    ]
    assert [a.probability for a in event.alternatives] == pytest.approx([0.25, 0.2, 0.1])


def test_alternatives_skip_no_chord_and_labels_naming_an_offered_chord() -> None:
    # N and Am/C (the same chord as Am once its bass is dropped) rank high but aren't offered.
    rows = [(0.35, 0.2, 0.15, 0.0, 0.0, 0.05, 0.25)] * 2

    (event,) = segment(_alt_frame_probs(rows), beat_times=())

    assert [(a.root_pitch_class, a.quality) for a in event.alternatives] == [
        (9, "min"),
        (4, "min"),
    ]


def test_labels_the_model_gave_no_probability_are_not_offered() -> None:
    frame_probs = _build_frame_probs(["C:maj"] * 3)

    (event,) = segment(frame_probs, beat_times=())

    assert event.alternatives == ()
