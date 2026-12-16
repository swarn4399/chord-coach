"""Chart stabilisation for progressive analysis: a commit line behind the audio's end (ADR-0042).

While a recording grows, each re-analysis pass can relabel chords near the end of the
audio, where the model hasn't heard what comes next. A chord ending more than
`COMMIT_MARGIN_SECONDS` before the end of the audio is *committed*: frozen, label, times,
`is_passing` and Simple view alike, for the rest of the recording. Later passes only
replace what comes after the last committed chord, which is *provisional*.

Pure: no I/O.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from engine.analysis.vocab import simplify
from engine.core.types import ChordEvent

# Measured on three eval songs with 5 s passes: Detailed labels changed up to 5 s back
# from the end of the audio, Simple and passing flags up to 9 s back (ADR-0042).
COMMIT_MARGIN_SECONDS: Final[float] = 10.0


@dataclass(frozen=True)
class StableChart:
    """A progressive chart: committed chords, then provisional ones, in both views.

    A chord ending at or before `committed_until` is committed; the rest are provisional.
    """

    committed: tuple[ChordEvent, ...] = ()
    committed_simple: tuple[ChordEvent, ...] = ()
    provisional: tuple[ChordEvent, ...] = ()
    provisional_simple: tuple[ChordEvent, ...] = ()
    committed_until: float = 0.0

    @property
    def detailed(self) -> tuple[ChordEvent, ...]:
        return self.committed + self.provisional

    @property
    def simple(self) -> tuple[ChordEvent, ...]:
        return self.committed_simple + self.provisional_simple


def stabilize(
    previous: StableChart, events: Sequence[ChordEvent], audio_seconds: float
) -> StableChart:
    """The next chart, from the previous one and a fresh pass over `audio_seconds` of audio.

    The previous chart's committed chords are kept as they are; the fresh pass supplies
    everything after them (a chord spanning the commit line is cut at it). Of those, the
    chords ending by `audio_seconds - COMMIT_MARGIN_SECONDS` become committed too.

    Each part's Simple view is reduced separately, so a merge can't reach back across a
    commit line and change a committed chord.
    """
    after = _after(events, previous.committed_until)
    line = audio_seconds - COMMIT_MARGIN_SECONDS
    newly_committed = tuple(event for event in after if event.end_time <= line)
    provisional = after[len(newly_committed) :]
    return StableChart(
        committed=previous.committed + newly_committed,
        committed_simple=previous.committed_simple + simplify(newly_committed),
        provisional=provisional,
        provisional_simple=simplify(provisional),
        committed_until=newly_committed[-1].end_time
        if newly_committed
        else previous.committed_until,
    )


def _after(events: Sequence[ChordEvent], time: float) -> tuple[ChordEvent, ...]:
    """The events after `time`, with one that spans it cut to start there."""
    return tuple(
        event if event.start_time >= time else event.model_copy(update={"start_time": time})
        for event in events
        if event.end_time > time
    )
