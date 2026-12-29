"""Progressive re-analysis of one mic recording as it streams in (ADR-0004, ADR-0042).

Each time the buffer has grown by `PASS_INTERVAL_SECONDS` of audio and no pass is
running, the whole recording so far is analysed in a worker thread, so audio keeps
arriving meanwhile; a pass that would overlap a running one is skipped, not queued.
Each result goes through `stabilize` and out as a `ChartMessage`. `finish` waits for a
running pass, discards it, and returns the final chart from a full pass, with its
sections and keys, and the beats it was segmented on, for saving (ADR-0052); live charts
carry no sections (ADR-0045) and no keys (ADR-0057).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Final
from uuid import uuid4

import numpy as np
from numpy.typing import NDArray

from engine.analysis.audio_buffer import AudioBuffer
from engine.analysis.sections import find_sections
from engine.analysis.stabilize import StableChart, stabilize
from engine.analysis.vocab import simplify
from engine.core.types import Analysis, ChordEvent, KeyStretch, Section
from engine.models.base import ChordModel
from engine.pipeline import Chart, analyze_samples
from engine.server.protocol import SAMPLE_RATE_HZ, ChartMessage
from engine.theory.explanations import explained_patterns
from engine.theory.key import detect_keys
from engine.theory.numerals import label_chords

PASS_INTERVAL_SECONDS: Final[float] = 5.0
_PASS_INTERVAL_SAMPLES: Final[int] = int(PASS_INTERVAL_SECONDS * SAMPLE_RATE_HZ)


class AnalysisFailedError(Exception):
    """A pass raised; the message says why."""


class ProgressiveAnalysis:
    """One recording's buffer, its stable chart and the pass in progress."""

    def __init__(
        self,
        buffer: AudioBuffer,
        model: ChordModel,
        send_chart: Callable[[ChartMessage], Awaitable[None]],
    ) -> None:
        self._buffer = buffer
        self._model = model
        self._send_chart = send_chart
        self._song_id = str(uuid4())
        self._chart = StableChart()
        self._samples_at_last_pass = 0
        self._running = False
        self._pass: asyncio.Task[None] | None = None
        self._stopping = False
        self._error: AnalysisFailedError | None = None

    @property
    def sample_count(self) -> int:
        return len(self._buffer)

    def append(self, samples: NDArray[np.float32]) -> None:
        """Buffers samples, starting a pass if one is due. Raises if a pass failed."""
        if self._error:
            raise self._error
        self._buffer.append(samples)
        due = len(self._buffer) - self._samples_at_last_pass >= _PASS_INTERVAL_SAMPLES
        if due and not self._running:
            self._samples_at_last_pass = len(self._buffer)
            self._running = True
            self._pass = asyncio.create_task(self._run_pass(self._buffer.samples()))

    async def finish(self) -> tuple[Analysis, tuple[float, ...]]:
        """The final chart from a full pass over the whole recording, and its beats.

        Waits for a running pass first and discards its result. Raises if any pass failed.
        """
        self._stopping = True
        if self._pass:
            await self._pass
        if self._error:
            raise self._error
        samples = self._buffer.samples()
        chart = await self._analyze(samples) if samples.size else Chart((), ())
        simple = simplify(chart.events)
        sections = find_sections(simple, chart.beat_times)
        keys = detect_keys(chart.events)
        return self._analysis(chart.events, simple, sections, keys), chart.beat_times

    def close(self) -> None:
        """The connection is gone: abandon a running pass (its thread runs to the end)."""
        if self._pass:
            self._pass.cancel()

    async def _run_pass(self, samples: NDArray[np.float32]) -> None:
        try:
            chart = await self._analyze(samples)
        except AnalysisFailedError as error:
            self._error = error
            return
        finally:
            # Cleared before the chart goes out, so audio that arrives once the page
            # has the chart can start the next pass.
            self._running = False
        if self._stopping:
            return
        self._chart = stabilize(self._chart, chart.events, samples.size / SAMPLE_RATE_HZ)
        # A growing chart gets no sections or keys: they'd change every pass (ADR-0045).
        analysis = self._analysis(self._chart.detailed, self._chart.simple, (), ())
        await self._send_chart(
            ChartMessage(analysis=analysis, committed_until=self._chart.committed_until)
        )

    async def _analyze(self, samples: NDArray[np.float32]) -> Chart:
        try:
            return await asyncio.to_thread(analyze_samples, samples, SAMPLE_RATE_HZ, self._model)
        except Exception as error:
            raise AnalysisFailedError(f"analysis failed: {error}") from error

    def _analysis(
        self,
        events: tuple[ChordEvent, ...],
        simple: tuple[ChordEvent, ...],
        sections: tuple[Section, ...],
        keys: tuple[KeyStretch, ...],
    ) -> Analysis:
        return Analysis(
            song_id=self._song_id,
            model_name=self._model.name,
            chord_events=events,
            simple_chord_events=simple,
            sections=sections,
            keys=keys,
            chord_labels=label_chords(events, keys),
            simple_chord_labels=label_chords(simple, keys),
            patterns=explained_patterns(simple, keys),
            created_at=datetime.now(UTC),
        )
