"""`/record`'s progressive re-analysis, with a fake model (ADR-0042).

The gate, with real BTC, is test_progressive_gate.py.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Iterator
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession
from starlette.websockets import WebSocketDisconnect

from engine.analysis.audio_buffer import AudioBuffer
from engine.core.types import Key, Section
from engine.server import progressive as progressive_module
from engine.server.app import app
from engine.server.progressive import AnalysisFailedError, ProgressiveAnalysis
from engine.theory.numerals import key_stretch
from tests.server.fake_model import FakeModel, fake_model_in_app

START = {
    "type": "start",
    "protocol_version": 2,
    "clip": {"sample_rate_hz": 22050, "channels": 1, "source": "mic"},
}
STOP = {"type": "stop"}
FRAME = np.zeros(2205, dtype="<f4").tobytes()  # the page's ~100 ms batches (ADR-0040)


@pytest.fixture
def fake_model() -> Iterator[FakeModel]:
    with fake_model_in_app() as model:
        yield model


def _send_seconds(ws: WebSocketTestSession, seconds: float) -> None:
    for _ in range(round(seconds * 10)):
        ws.send_bytes(FRAME)


def _stop(ws: WebSocketTestSession) -> list[dict[str, Any]]:
    """Every reply up to and including `stopped`."""
    ws.send_json(STOP)
    replies: list[dict[str, Any]] = [ws.receive_json()]
    while replies[-1]["type"] != "stopped":
        replies.append(ws.receive_json())
    return replies


def test_a_chart_follows_every_5_seconds_of_audio(fake_model: FakeModel) -> None:
    with TestClient(app).websocket_connect("/record") as ws:
        ws.send_json(START)
        _send_seconds(ws, 4.9)
        _send_seconds(ws, 0.1)
        first = ws.receive_json()
        _send_seconds(ws, 5)
        second = ws.receive_json()
        replies = _stop(ws)

    assert [first["type"], second["type"]] == ["chart", "chart"]
    assert fake_model.seconds == [5.0, 10.0, 10.0]  # two passes, then the final one
    assert second["committed_until"] == 0  # nothing ends 10 s before the end yet
    assert second["analysis"]["model_name"] == "fake"
    assert second["analysis"]["song_id"] == first["analysis"]["song_id"]
    assert [reply["type"] for reply in replies] == ["stopped"]


def test_only_the_stopped_chart_has_sections(
    fake_model: FakeModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    section = Section(label="A", start_time=0.0, end_time=5.0)
    monkeypatch.setattr(progressive_module, "find_sections", lambda *_: (section,))
    with TestClient(app).websocket_connect("/record") as ws:
        ws.send_json(START)
        _send_seconds(ws, 5)
        chart = ws.receive_json()
        [stopped] = _stop(ws)

    assert chart["analysis"]["sections"] == []
    assert stopped["analysis"]["sections"] == [section.model_dump(mode="json")]


def test_only_the_stopped_chart_has_keys_and_labels(
    fake_model: FakeModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    stretch = key_stretch(0.0, 5.0, Key(tonic_pitch_class=0, mode="major"))
    monkeypatch.setattr(progressive_module, "detect_keys", lambda _events: (stretch,))
    with TestClient(app).websocket_connect("/record") as ws:
        ws.send_json(START)
        _send_seconds(ws, 5)
        chart = ws.receive_json()
        [stopped] = _stop(ws)

    assert chart["analysis"]["keys"] == []
    assert chart["analysis"]["chord_labels"] == []
    assert chart["analysis"]["patterns"] == []
    assert stopped["analysis"]["keys"] == [stretch.model_dump(mode="json")]
    final = stopped["analysis"]
    assert len(final["chord_labels"]) == len(final["chord_events"])
    assert len(final["simple_chord_labels"]) == len(final["simple_chord_events"])


def test_a_pass_is_skipped_not_queued_while_one_is_running(fake_model: FakeModel) -> None:
    fake_model.release.clear()
    with TestClient(app).websocket_connect("/record") as ws:
        ws.send_json(START)
        _send_seconds(ws, 5)
        assert fake_model.entered.wait(timeout=10)
        _send_seconds(ws, 10)  # two more passes' worth, while the first runs
        fake_model.release.set()
        chart = ws.receive_json()
        replies = _stop(ws)

    assert chart["type"] == "chart"
    assert fake_model.seconds == [5.0, 15.0]  # the first pass, then the final one
    assert replies[-1]["samples"] == 15 * 22050


def test_stop_waits_for_a_running_pass_and_discards_it(fake_model: FakeModel) -> None:
    fake_model.release.clear()
    with TestClient(app).websocket_connect("/record") as ws:
        ws.send_json(START)
        _send_seconds(ws, 5)
        assert fake_model.entered.wait(timeout=10)
        ws.send_json(STOP)
        fake_model.release.set()
        reply = ws.receive_json()

    assert reply["type"] == "stopped"
    assert fake_model.seconds == [5.0, 5.0]
    assert reply["analysis"]["chord_events"]


def test_an_empty_recording_gets_an_empty_chart(fake_model: FakeModel) -> None:
    with TestClient(app).websocket_connect("/record") as ws:
        ws.send_json(START)
        (reply,) = _stop(ws)

    assert reply["samples"] == 0
    assert reply["analysis"]["chord_events"] == []
    assert fake_model.seconds == []


def test_a_failed_pass_is_reported_then_the_connection_closes(fake_model: FakeModel) -> None:
    fake_model.error = RuntimeError("model broke")
    with TestClient(app).websocket_connect("/record") as ws:
        ws.send_json(START)
        _send_seconds(ws, 5)
        assert fake_model.entered.wait(timeout=10)
        ws.send_json(STOP)  # stop waits for the pass, so its failure is certain to arrive
        reply = ws.receive_json()
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()

    assert reply == {"type": "error", "message": "analysis failed: model broke"}
    assert closed.value.code == 1011


def test_a_failed_pass_surfaces_with_the_next_audio(fake_model: FakeModel) -> None:
    fake_model.error = RuntimeError("model broke")
    frame = np.zeros(2205, dtype=np.float32)

    async def no_chart(_chart: object) -> None:
        raise AssertionError("a failed pass sent a chart")

    async def append_until_it_fails() -> AnalysisFailedError:
        progressive = ProgressiveAnalysis(AudioBuffer(), fake_model, no_chart)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                progressive.append(frame)
            except AnalysisFailedError as error:
                return error
            await asyncio.sleep(0.01)  # audio keeps arriving while the pass runs
        raise AssertionError("the failure never surfaced")

    error = asyncio.run(append_until_it_fails())

    assert str(error) == "analysis failed: model broke"
