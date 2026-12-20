"""The `/record` WebSocket's ingestion and protocol rules (ADR-0041, protocol v2 since
ADR-0042). The first test is task 3.2's gate; re-analysis is tested in test_progressive."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from numpy.typing import NDArray
from starlette.websockets import WebSocketDisconnect

from engine.analysis.audio_buffer import AudioBuffer
from engine.server.app import app, new_audio_buffer
from tests.server.fake_model import FakeModel, fake_model_in_app

START = {
    "type": "start",
    "protocol_version": 2,
    "clip": {"sample_rate_hz": 22050, "channels": 1, "source": "mic"},
}
STOP = {"type": "stop"}
FRAME_SAMPLES = 2205  # the page's ~100 ms batches (ADR-0040)

pytestmark = pytest.mark.usefixtures("fake_model")


@pytest.fixture
def fake_model() -> Iterator[FakeModel]:
    with fake_model_in_app() as model:
        yield model


@pytest.fixture
def buffers() -> Iterator[list[AudioBuffer]]:
    """Every buffer the endpoint creates, so a test can inspect what it received."""
    created: list[AudioBuffer] = []

    def keep_buffer() -> AudioBuffer:
        created.append(AudioBuffer())
        return created[-1]

    app.dependency_overrides[new_audio_buffer] = keep_buffer
    yield created
    app.dependency_overrides.clear()


def _recording_wav(tmp_path: Path) -> NDArray[np.float32]:
    """A few seconds of a sweep plus seeded noise, written as a float32 WAV and read back.

    Not silence: a dropped, repeated or reordered frame must change the samples.
    """
    t = np.arange(int(3.25 * 22050)) / 22050
    sweep = 0.5 * np.sin(2 * np.pi * (100 + 400 * t) * t)
    noise = 0.05 * np.random.default_rng(0).standard_normal(t.size)
    path = tmp_path / "recording.wav"
    sf.write(path, (sweep + noise).astype(np.float32), 22050, subtype="FLOAT")
    samples, _rate = sf.read(path, dtype="float32")
    return np.asarray(samples, dtype=np.float32)


def test_a_streamed_wav_arrives_in_the_buffer_identically(
    buffers: list[AudioBuffer], tmp_path: Path
) -> None:
    samples = _recording_wav(tmp_path)
    assert samples.size % FRAME_SAMPLES != 0  # so the last frame is a short one

    with TestClient(app).websocket_connect("/record") as ws:
        ws.send_json(START)
        for start in range(0, samples.size, FRAME_SAMPLES):
            ws.send_bytes(samples[start : start + FRAME_SAMPLES].astype("<f4").tobytes())
        ws.send_json(STOP)
        reply = ws.receive_json()

    assert reply["type"] == "stopped"
    assert reply["samples"] == samples.size
    np.testing.assert_array_equal(buffers[0].samples(), samples)


@pytest.mark.parametrize(
    ("frames", "expected"),
    [
        ([{**START, "protocol_version": 1}], "protocol version 1 not supported; server speaks 2"),
        (
            [{**START, "clip": {**START["clip"], "sample_rate_hz": 48000}}],  # type: ignore[dict-item]
            "sample rate 48000 Hz not supported",
        ),
        ([b"\x00\x00\x00\x00"], "audio arrived before 'start'"),
        ([STOP], "'stop' arrived before 'start'"),
        ([START, START], "'start' arrived twice"),
        ([START, STOP, b"\x00\x00\x00\x00"], "nothing may follow 'stop'"),
        (["not json"], "unparseable message"),
        ([{"type": "pause"}], "invalid message"),
        ([START, b"\x00\x00\x00"], "a 3-byte audio frame isn't whole float32 samples"),
    ],
)
def test_a_protocol_error_is_reported_then_the_connection_closes(
    frames: list[dict[str, object] | bytes | str], expected: str
) -> None:
    with TestClient(app).websocket_connect("/record") as ws:
        for frame in frames:
            if isinstance(frame, bytes):
                ws.send_bytes(frame)
            elif isinstance(frame, str):
                ws.send_text(frame)
            else:
                ws.send_json(frame)
        replies = [ws.receive_json()]
        while replies[-1]["type"] == "stopped":
            replies.append(ws.receive_json())

        assert replies[-1]["type"] == "error"
        assert expected in replies[-1]["message"]
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
