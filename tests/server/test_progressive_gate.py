"""Task 3.3's gate: on a replayed recording, chords already shown as committed never change.

Replays the first 90 s of an eval song through `/record` with real BTC, in step with the
server: 5 s of audio, then wait for that pass's chart. Sending as fast as possible would
make which passes run depend on timing. Skipped without the BTC checkpoint or the eval
audio, which aren't in git. Takes ~20 s.
"""

from __future__ import annotations

import itertools
from pathlib import Path
from typing import Any

import librosa
import numpy as np
import pytest
from fastapi.testclient import TestClient

from engine.models.btc import DEFAULT_CHECKPOINT
from engine.pipeline import analyze_samples
from engine.server.app import app, get_model

SONG = Path(__file__).resolve().parents[2] / "eval" / "data" / "audio" / "let_it_be.mp3"
SAMPLE_RATE_HZ = 22050
SECONDS = 90
FRAME_SAMPLES = 2205  # the page's ~100 ms batches (ADR-0040)
FRAMES_PER_PASS = 50  # 5 s
GRID_SECONDS = 0.1

START = {
    "type": "start",
    "protocol_version": 2,
    "clip": {"sample_rate_hz": SAMPLE_RATE_HZ, "channels": 1, "source": "mic"},
}

Event = dict[str, Any]


def _label_at(events: list[Event], time: float) -> tuple[Any, ...] | None:
    for event in events:
        if event["start_time"] <= time < event["end_time"]:
            return (
                event["root_pitch_class"],
                event["quality"],
                event["bass_pitch_class"],
                event["is_passing"],
            )
    return None


def _changes(charts: list[dict[str, Any]], view: str) -> tuple[int, int]:
    """(committed, provisional): how often a shown 0.1 s point changed label afterwards,
    split by whether it was committed when it changed."""
    committed = provisional = 0
    for earlier, later in itertools.pairwise(charts):
        shown_until = max((e["end_time"] for e in earlier["analysis"][view]), default=0.0)
        for step in range(int(shown_until / GRID_SECONDS)):
            time = (step + 0.5) * GRID_SECONDS
            if _label_at(earlier["analysis"][view], time) != _label_at(
                later["analysis"][view], time
            ):
                if time < earlier["committed_until"]:
                    committed += 1
                else:
                    provisional += 1
    return committed, provisional


def _without_ids(events: list[Event]) -> list[Event]:
    return [{key: value for key, value in event.items() if key != "id"} for event in events]


def test_committed_chords_never_change_on_a_replayed_recording() -> None:
    if not DEFAULT_CHECKPOINT.is_file() or not SONG.is_file():
        pytest.skip("needs the BTC checkpoint and the eval audio (make fetch-btc-assets, eval)")
    samples, _rate = librosa.load(SONG, sr=SAMPLE_RATE_HZ, mono=True, duration=SECONDS)
    samples = samples.astype(np.float32)
    frames = [samples[i : i + FRAME_SAMPLES] for i in range(0, samples.size, FRAME_SAMPLES)]

    charts: list[dict[str, Any]] = []
    with TestClient(app).websocket_connect("/record") as ws:
        ws.send_json(START)
        for index, frame in enumerate(frames, start=1):
            ws.send_bytes(frame.astype("<f4").tobytes())
            if index % FRAMES_PER_PASS == 0:
                charts.append(ws.receive_json())
        ws.send_json({"type": "stop"})
        stopped = ws.receive_json()

    assert [chart["type"] for chart in charts] == ["chart"] * (SECONDS // 5)
    commit_lines = [chart["committed_until"] for chart in charts]
    assert commit_lines == sorted(commit_lines)
    assert commit_lines[-1] > 0
    for view in ("chord_events", "simple_chord_events"):
        committed, provisional = _changes(charts, view)
        print(f"{view}: {committed} committed, {provisional} provisional changes")
        assert committed == 0, f"{view}: {committed} committed changes ({provisional} provisional)"

    expected = analyze_samples(samples, SAMPLE_RATE_HZ, get_model("btc"))
    assert stopped["type"] == "stopped"
    assert _without_ids(stopped["analysis"]["chord_events"]) == _without_ids(
        [event.model_dump(mode="json") for event in expected.events]
    )
