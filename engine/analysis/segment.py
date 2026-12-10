"""Pure segmentation: `FrameProbs` + beat times -> `ChordEvent` sequence.

A `ChordEvent` is "stable" if its start aligns with a beat (within tolerance), or
"passing" if it starts strictly between two beats - a sub-beat chord change (ADR-0006,
ADR-0025). Frames whose best label is "no chord"/"unclassifiable" (vocab.NO_CHORD_LABELS)
produce no `ChordEvent` at all: a gap in the sequence means silence or an unclassifiable
stretch, not an error - see ADR-0025.
"""

from __future__ import annotations

from collections.abc import Sequence

from engine.analysis.vocab import parse_chord_label
from engine.core.types import ChordEvent, FrameProbs

DEFAULT_BEAT_ALIGNMENT_TOLERANCE_S = 0.05


def segment(
    frame_probs: FrameProbs,
    beat_times: Sequence[float],
    *,
    beat_alignment_tolerance_s: float = DEFAULT_BEAT_ALIGNMENT_TOLERANCE_S,
) -> tuple[ChordEvent, ...]:
    labeled_frames = _best_label_per_frame(frame_probs)
    runs = _merge_runs(frame_probs.frame_times, labeled_frames)

    events: list[ChordEvent] = []
    for start, end, label, confidence in runs:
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
                is_passing=not _starts_on_beat(start, beat_times, beat_alignment_tolerance_s),
                confidence=confidence,
            )
        )
    return tuple(events)


def _best_label_per_frame(frame_probs: FrameProbs) -> list[tuple[str, float]]:
    labeled: list[tuple[str, float]] = []
    for row in frame_probs.probabilities:
        best_index = max(range(len(row)), key=row.__getitem__)
        labeled.append((frame_probs.vocabulary[best_index], row[best_index]))
    return labeled


def _merge_runs(
    frame_times: Sequence[float], labeled_frames: Sequence[tuple[str, float]]
) -> list[tuple[float, float, str, float]]:
    """Consecutive frames sharing a label become one (start, end, label, avg_confidence) run."""
    if not frame_times:
        return []

    # A run ends where the next frame starts, so consecutive events meet exactly (adding
    # the frame step instead drifts by float rounding and makes them overlap). Frames
    # needn't be evenly spaced (Chordino's are its change points, ADR-0028); only the
    # last run borrows the first frame step as its length.
    frame_duration = frame_times[1] - frame_times[0] if len(frame_times) > 1 else 0.0
    end_times = [*frame_times[1:], frame_times[-1] + frame_duration]

    runs: list[tuple[float, float, str, float]] = []
    run_start = 0
    for i in range(1, len(labeled_frames) + 1):
        if i == len(labeled_frames) or labeled_frames[i][0] != labeled_frames[run_start][0]:
            label = labeled_frames[run_start][0]
            confidences = [c for _, c in labeled_frames[run_start:i]]
            runs.append(
                (
                    frame_times[run_start],
                    end_times[i - 1],
                    label,
                    sum(confidences) / len(confidences),
                )
            )
            run_start = i
    return runs


def _starts_on_beat(start_time: float, beat_times: Sequence[float], tolerance_s: float) -> bool:
    if not beat_times:
        return True  # no beat grid to compare against - don't flag anything as passing
    if start_time <= beat_times[0] + tolerance_s:
        return True  # before/at the first tracked beat: not a mid-beat deviation
    return any(abs(start_time - beat) <= tolerance_s for beat in beat_times)
