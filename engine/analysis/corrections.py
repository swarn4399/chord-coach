"""Pure: a Detailed chart with the user's fixes applied (task 4.5, ADR-0054).

A `Correction` says "from its start to its end the chord is `corrected`". Applying one
replaces the events inside that span with the corrected chord and trims the events that
stick out of it. The model's chart itself is never changed: fixes are kept apart and
applied on load (ADR-0008), so the Simple view and sections recomputed from the result
include them.
"""

from __future__ import annotations

from collections.abc import Sequence

from engine.core.types import ChordEvent, Correction


def apply_corrections(
    events: Sequence[ChordEvent], corrections: Sequence[Correction]
) -> tuple[ChordEvent, ...]:
    """`events` with each correction's chord over its span; corrections must not overlap.

    A corrected chord is passing only if every chord it replaces was: fixing a passing
    chord keeps it out of the Simple view, while a fix spanning a main chord does not.
    """
    chart = list(events)
    for correction in corrections:
        chart = _apply(chart, correction.corrected)
    return tuple(sorted(chart, key=lambda event: event.start_time))


def _apply(chart: list[ChordEvent], fix: ChordEvent) -> list[ChordEvent]:
    kept: list[ChordEvent] = []
    replaced: list[ChordEvent] = []
    for event in chart:
        if event.end_time <= fix.start_time or event.start_time >= fix.end_time:
            kept.append(event)
            continue
        replaced.append(event)
        if event.start_time < fix.start_time:
            kept.append(event.model_copy(update={"end_time": fix.start_time}))
        if event.end_time > fix.end_time:
            # A second piece of the same event needs its own id.
            after = ChordEvent(**(event.model_dump(exclude={"id"}) | {"start_time": fix.end_time}))
            kept.append(after)
    passing = bool(replaced) and all(event.is_passing for event in replaced)
    kept.append(fix.model_copy(update={"is_passing": passing}))
    return kept
