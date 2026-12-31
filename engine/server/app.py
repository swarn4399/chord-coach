"""FastAPI app: `POST /analyze`, `GET /health`, the `/record` WebSocket and `/songs`.

`POST /analyze` turns an uploaded audio file into an `Analysis`, running the same
`pipeline.analyze` as the CLI (ADR-0032). `GET /health` tells the page the server is up
(ADR-0044), and which contracts version it speaks, so a stale server shows (ADR-0056).
`/record` takes one streamed mic recording into an `AudioBuffer` (ADR-0041),
re-analysing it as it grows (protocol v2, ADR-0042). Both save what they analyse to the
song library, which `/songs` serves (ADR-0052). Run locally with `make serve`.
"""

from __future__ import annotations

import asyncio
import functools
import json
import tempfile
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import librosa
import numpy as np
from fastapi import Depends, FastAPI, HTTPException, UploadFile, WebSocket, status
from numpy.typing import NDArray
from pydantic import ValidationError

from engine.analysis.audio_buffer import AudioBuffer
from engine.analysis.sections import find_sections
from engine.analysis.vocab import simplify
from engine.core.types import CONTRACTS_SCHEMA_VERSION, Analysis
from engine.models.base import ChordModel
from engine.models.registry import MODEL_NAMES, load_model
from engine.pipeline import analyze
from engine.server.progressive import AnalysisFailedError, ProgressiveAnalysis
from engine.server.protocol import (
    CLIENT_MESSAGE,
    PROTOCOL_VERSION,
    SAMPLE_RATE_HZ,
    ChartMessage,
    ErrorMessage,
    StartMessage,
    StopMessage,
    StoppedMessage,
)
from engine.server.songs import LibraryDep, router, save_recording, save_upload
from engine.theory.explanations import explained_patterns
from engine.theory.key import detect_keys
from engine.theory.numerals import label_chords

app = FastAPI(title="Chord Coach")
app.include_router(router)


@functools.cache
def get_model(name: str) -> ChordModel:
    """Each model is loaded once per process: BTC's checkpoint takes seconds to load."""
    return load_model(name)


@app.get("/health")
def health() -> dict[str, str | int]:
    """The page checks this every few seconds; it does no work and loads no model."""
    return {"status": "ok", "contracts_version": CONTRACTS_SCHEMA_VERSION}


@app.post("/analyze")
def analyze_upload(file: UploadFile, library: LibraryDep, model: str = "btc") -> Analysis:
    """The chord chart for an uploaded audio file: Detailed and Simple views, and sections.

    The song is saved to the library, and `song_id` is its id. A file already saved gets
    its saved chart back without running the model (ADR-0052). One that isn't audio is refused.
    """
    if model not in MODEL_NAMES:
        raise HTTPException(422, f"Unknown model {model!r}; known models: {', '.join(MODEL_NAMES)}")
    data = file.file.read()
    if (saved := library.find_song(data)) is not None:
        return library.load_song(saved.song.id)[1]
    # Models read a path, and the suffix tells the decoder the format (.mp3, .wav, ...).
    suffix = Path(file.filename or "").suffix
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / f"upload{suffix}"
        audio.write_bytes(data)
        duration = _duration_seconds(audio, file.filename)
        chart = analyze(audio, get_model(model))
    simple = simplify(chart.events)
    keys = detect_keys(chart.events)
    analysis = Analysis(
        song_id=str(uuid4()),
        model_name=model,
        chord_events=chart.events,
        simple_chord_events=simple,
        sections=find_sections(simple, chart.beat_times),
        keys=keys,
        chord_labels=label_chords(chart.events, keys),
        simple_chord_labels=label_chords(simple, keys),
        patterns=explained_patterns(simple, keys),
        created_at=datetime.now(UTC),
    )
    save_upload(library, analysis, chart.beat_times, data, file.filename or "", duration)
    return analysis


def _duration_seconds(audio: Path, name: str | None) -> float:
    """How long an uploaded file is, refusing one that can't be read as audio (ADR-0066)."""
    try:
        seconds = float(librosa.get_duration(path=audio))
    except Exception:  # each decoder raises its own type, down to EOFError
        seconds = 0.0
    if seconds == 0:
        message = f"Couldn't read {name or 'this file'} as audio. Try an MP3 or WAV file."
        raise HTTPException(422, message)
    return seconds


class _ProtocolError(Exception):
    """The client broke protocol v1; the message says how."""


def new_audio_buffer() -> AudioBuffer:
    """Each recording's buffer; a dependency so tests can keep hold of it."""
    return AudioBuffer()


def record_model() -> ChordModel:
    """The model live recordings are analysed with; a dependency so tests can swap it."""
    return get_model("btc")


@app.websocket("/record")
async def record(
    websocket: WebSocket,
    buffer: Annotated[AudioBuffer, Depends(new_audio_buffer)],
    model: Annotated[ChordModel, Depends(record_model)],
    library: LibraryDep,
) -> None:
    """One mic recording: start, binary audio frames, stop (ADR-0041), with a chart
    after each re-analysis pass and the final chart on stop (protocol v2, ADR-0042).

    The buffer lives as long as the connection. A finished recording with any audio is
    saved to the library before the final chart goes out (ADR-0052). A protocol error
    or a failed analysis is reported with an `ErrorMessage` and the connection is closed.
    """
    await websocket.accept()

    async def send_chart(chart: ChartMessage) -> None:
        await websocket.send_text(chart.model_dump_json())

    async def save(analysis: Analysis, beat_times: tuple[float, ...]) -> None:
        if len(buffer):
            samples = buffer.samples()
            await asyncio.to_thread(save_recording, library, analysis, beat_times, samples)

    progressive = ProgressiveAnalysis(buffer, model, send_chart)
    try:
        await _receive_recording(websocket, progressive, save)
    except _ProtocolError as error:
        await _close_with_error(websocket, str(error), status.WS_1008_POLICY_VIOLATION)
    except AnalysisFailedError as error:
        await _close_with_error(websocket, str(error), status.WS_1011_INTERNAL_ERROR)
    finally:
        progressive.close()


async def _close_with_error(websocket: WebSocket, message: str, code: int) -> None:
    await websocket.send_text(ErrorMessage(message=message).model_dump_json())
    await websocket.close(code=code)


async def _receive_recording(
    websocket: WebSocket,
    progressive: ProgressiveAnalysis,
    save: Callable[[Analysis, tuple[float, ...]], Awaitable[None]],
) -> None:
    """Reads start, then audio until stop; returns when the client disconnects."""
    first = await _receive(websocket)
    if first is None:
        return
    if isinstance(first, bytes):
        raise _ProtocolError("audio arrived before 'start'")
    _check_start(_parse(first))
    while (frame := await _receive(websocket)) is not None:
        if isinstance(frame, bytes):
            progressive.append(_samples(frame))
            continue
        if isinstance(_parse(frame), StartMessage):
            raise _ProtocolError("'start' arrived twice")
        analysis, beat_times = await progressive.finish()
        await save(analysis, beat_times)
        stopped = StoppedMessage(samples=progressive.sample_count, analysis=analysis)
        await websocket.send_text(stopped.model_dump_json())
        if await _receive(websocket) is not None:
            raise _ProtocolError("nothing may follow 'stop'")
        return


async def _receive(websocket: WebSocket) -> str | bytes | None:
    """The next text or binary frame, or None once the client has disconnected."""
    message = await websocket.receive()
    if message["type"] == "websocket.disconnect":
        return None
    text: str | None = message.get("text")
    return text if text is not None else bytes(message["bytes"])


def _parse(text: str) -> StartMessage | StopMessage:
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as error:
        raise _ProtocolError(f"unparseable message: {error}") from error
    # Checked before validation, so a page on another version is told so plainly.
    if isinstance(raw, dict) and raw.get("type") == "start":
        version = raw.get("protocol_version")
        if version != PROTOCOL_VERSION:
            raise _ProtocolError(
                f"protocol version {version!r} not supported; server speaks {PROTOCOL_VERSION}"
            )
    try:
        return CLIENT_MESSAGE.validate_python(raw)
    except ValidationError as error:
        raise _ProtocolError(f"invalid message: {error}") from error


def _check_start(message: StartMessage | StopMessage) -> None:
    if isinstance(message, StopMessage):
        raise _ProtocolError("'stop' arrived before 'start'")
    if message.clip.sample_rate_hz != SAMPLE_RATE_HZ:
        raise _ProtocolError(
            f"sample rate {message.clip.sample_rate_hz} Hz not supported; send {SAMPLE_RATE_HZ} Hz"
        )


def _samples(frame: bytes) -> NDArray[np.float32]:
    """A binary frame's float32 little-endian samples."""
    if len(frame) % 4:
        raise _ProtocolError(f"a {len(frame)}-byte audio frame isn't whole float32 samples")
    return np.frombuffer(frame, dtype="<f4")
