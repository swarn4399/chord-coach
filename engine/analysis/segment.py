"""Pure segmentation: `FrameProbs` + beat times -> `ChordEvent` sequence.

A `ChordEvent` is "passing" if it lasts less than one beat - a brief chord between two
main ones (ADR-0006; ADR-0030 replaced ADR-0025's start-on-the-beat rule). Frames whose
best label is "no chord"/"unclassifiable" (vocab.NO_CHORD_LABELS) produce no `ChordEvent`
at all: a gap in the sequence means silence or an unclassifiable stretch, not an error -
see ADR-0025. Each `ChordEvent` keeps up to three runner-up labels, by their mean
probability over its frames, as suggestions for fixing it (ADR-0054).
"""

from __future__ import annotations

import itertools
import statistics
from collections.abc import Sequence
from typing import Final

from engine.analysis.vocab import parse_chord_label
from engine.core.types import ChordAlternative, ChordEvent, FrameProbs

MAX_ALTERNATIVES: Final = 3


def segment(frame_probs: FrameProbs, beat_times: Sequence[float]) -> tuple[ChordEvent, ...]:
    beat_period = _beat_period(beat_times)
    labeled_frames = _best_label_per_frame(frame_probs)
    runs = _merge_runs(frame_probs.frame_times, labeled_frames)

    events: list[ChordEvent] = []
    for first_frame, last_frame, start, end, label, confidence in runs:
        parsed = parse_chord_label(label)
        if parsed is None:
            continue
        root_pitch_class, quality = parsed
        events.append(
            ChordEvent(
                start_time=start,
                end_time=end,
                root_pitch_class=root_pitch_class,
                quality=quality,
                is_passing=beat_period is not None and end - start < beat_period,
                confidence=confidence,
                alternatives=_alternatives(frame_probs, first_frame, last_frame, parsed),
            )
        )
    return tuple(events)


def _alternatives(
    frame_probs: FrameProbs, first_frame: int, last_frame: int, chosen: tuple[int, str]
) -> tuple[ChordAlternative, ...]:
    """The most likely other chords over frames first_frame..last_frame, best first.

    No-chord labels, the chosen chord, labels naming a chord already offered (a slash
    bass is dropped by parsing) and labels the model gave no probability are skipped.
    """
    rows = frame_probs.probabilities[first_frame : last_frame + 1]
    means = [sum(column) / len(rows) for column in zip(*rows, strict=True)]
    offered: list[ChordAlternative] = []
    seen = {chosen}
    for index in sorted(range(len(means)), key=means.__getitem__, reverse=True):
        if len(offered) == MAX_ALTERNATIVES or means[index] <= 0:
            break
        parsed = parse_chord_label(frame_probs.vocabulary[index])
        if parsed is None or parsed in seen:
            continue
        seen.add(parsed)
        root_pitch_class, quality = parsed
        offered.append(
            ChordAlternative(
                root_pitch_class=root_pitch_class,
                quality=quality,
                probability=min(means[index], 1.0),
            )
        )
    return tuple(offered)


def _best_label_per_frame(frame_probs: FrameProbs) -> list[tuple[str, float]]:
    labeled: list[tuple[str, float]] = []
    for row in frame_probs.probabilities:
        best_index = max(range(len(row)), key=row.__getitem__)
        labeled.append((frame_probs.vocabulary[best_index], row[best_index]))
    return labeled


Run = tuple[int, int, float, float, str, float]


def _merge_runs(
    frame_times: Sequence[float], labeled_frames: Sequence[tuple[str, float]]
) -> list[Run]:
    """Consecutive frames sharing a label become one run: (first_frame, last_frame, start,
    end, label, avg_confidence)."""
    if not frame_times:
        return []

    # A run ends where the next frame starts, so consecutive events meet exactly (adding
    # the frame step instead drifts by float rounding and makes them overlap). Frames
    # needn't be evenly spaced (Chordino's are its change points, ADR-0028); only the
    # last run borrows the first frame step as its length.
    frame_duration = frame_times[1] - frame_times[0] if len(frame_times) > 1 else 0.0
    end_times = [*frame_times[1:], frame_times[-1] + frame_duration]

    runs: list[Run] = []
    run_start = 0
    for i in range(1, len(labeled_frames) + 1):
        if i == len(labeled_frames) or labeled_frames[i][0] != labeled_frames[run_start][0]:
            label = labeled_frames[run_start][0]
            confidences = [c for _, c in labeled_frames[run_start:i]]
            runs.append(
                (
                    run_start,
                    i - 1,
                    frame_times[run_start],
                    end_times[i - 1],
                    label,
                    sum(confidences) / len(confidences),
                )
            )
            run_start = i
    return runs


def _beat_period(beat_times: Sequence[float]) -> float | None:
    """The median gap between tracked beats, or None with fewer than two beats.

    The median, not the mean, so a few missed or extra beats don't move it. Without a
    period nothing is flagged as passing.
    """
    if len(beat_times) < 2:
        return None
    return statistics.median(later - earlier for earlier, later in itertools.pairwise(beat_times))
