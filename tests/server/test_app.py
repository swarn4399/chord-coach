"""Task 2.1's gate: POST /analyze, with a fake model so no checkpoint is needed; and
GET /health (ADR-0044)."""

from __future__ import annotations

import io
import wave
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from engine.analysis.vocab import simplify
from engine.core.types import (
    CONTRACTS_SCHEMA_VERSION,
    Analysis,
    ChordEvent,
    FrameProbs,
    Key,
    KeyStretch,
    Pattern,
    Section,
)
from engine.server import app as server
from engine.theory.numerals import key_stretch, label_chords


class _FakeModel:
    name = "btc"

    def __init__(self) -> None:
        self.seen_suffixes: list[str] = []

    def predict(self, audio_path: Path) -> FrameProbs:
        self.seen_suffixes.append(audio_path.suffix)
        # 0-2s C:maj, 2-4s A:min, then silence; one frame per second.
        labels = ["C:maj", "C:maj", "A:min", "A:min", "N"]
        vocabulary = ("A:min", "C:maj", "N")
        return FrameProbs(
            model_name=self.name,
            frame_times=(0.0, 1.0, 2.0, 3.0, 4.0),
            vocabulary=vocabulary,
            probabilities=tuple(
                tuple(1.0 if v == label else 0.0 for v in vocabulary) for label in labels
            ),
        )


@pytest.fixture
def fake_model(monkeypatch: pytest.MonkeyPatch) -> Iterator[_FakeModel]:
    model = _FakeModel()
    monkeypatch.setattr(server, "get_model", lambda name: model)
    yield model


@pytest.fixture
def client() -> TestClient:
    return TestClient(server.app)


def _silent_wav() -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(22050)
        wav_file.writeframes(np.zeros(5 * 22050, dtype=np.int16).tobytes())
    return buffer.getvalue()


def test_analyze_returns_an_analysis_of_the_upload(
    client: TestClient, fake_model: _FakeModel
) -> None:
    response = client.post("/analyze", files={"file": ("song.wav", _silent_wav(), "audio/wav")})

    assert response.status_code == 200
    analysis = Analysis.model_validate(response.json())
    assert analysis.model_name == "btc"
    assert [
        (e.start_time, e.end_time, e.root_pitch_class, e.quality) for e in analysis.chord_events
    ] == [(0.0, 2.0, 0, "maj"), (2.0, 4.0, 9, "min")]
    assert fake_model.seen_suffixes == [".wav"]


def test_analyze_returns_the_simple_view_alongside_the_detailed_one(
    client: TestClient, fake_model: _FakeModel
) -> None:
    response = client.post("/analyze", files={"file": ("song.wav", _silent_wav(), "audio/wav")})

    analysis = Analysis.model_validate(response.json())
    assert analysis.simple_chord_events
    assert analysis.simple_chord_events == simplify(analysis.chord_events)


def test_analyze_returns_the_sections_of_the_simple_view(
    client: TestClient, fake_model: _FakeModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    section = Section(label="A", start_time=0.0, end_time=4.0)
    seen: list[tuple[ChordEvent, ...]] = []

    def find_sections(events: tuple[ChordEvent, ...], _beats: object) -> tuple[Section, ...]:
        seen.append(events)
        return (section,)

    monkeypatch.setattr(server, "find_sections", find_sections)
    response = client.post("/analyze", files={"file": ("song.wav", _silent_wav(), "audio/wav")})

    analysis = Analysis.model_validate(response.json())
    assert analysis.sections == (section,)
    assert seen == [analysis.simple_chord_events]


def test_analyze_returns_the_keys_and_labels_of_both_views(
    client: TestClient, fake_model: _FakeModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    keys = (key_stretch(0.0, 1.0, Key(tonic_pitch_class=9, mode="minor")),)
    seen: list[tuple[ChordEvent, ...]] = []

    def detect_keys(events: tuple[ChordEvent, ...]) -> tuple[KeyStretch, ...]:
        seen.append(events)
        return keys

    monkeypatch.setattr(server, "detect_keys", detect_keys)
    response = client.post("/analyze", files={"file": ("song.wav", _silent_wav(), "audio/wav")})

    analysis = Analysis.model_validate(response.json())
    assert analysis.keys == keys
    assert seen == [analysis.chord_events]
    assert analysis.chord_labels == label_chords(analysis.chord_events, keys)
    assert analysis.simple_chord_labels == label_chords(analysis.simple_chord_events, keys)


def test_analyze_returns_the_patterns_of_the_simple_view(
    client: TestClient, fake_model: _FakeModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    pattern = Pattern(
        name="ii-V-I",
        start_time=0.0,
        end_time=1.0,
        numerals=("ii", "V", "I"),
        repeats=1,
        why_it_works="It pulls home.",
        listen_for="the pull.",
    )
    seen: list[tuple[ChordEvent, ...]] = []

    def explained_patterns(events: tuple[ChordEvent, ...], _keys: object) -> tuple[Pattern, ...]:
        seen.append(events)
        return (pattern,)

    monkeypatch.setattr(server, "explained_patterns", explained_patterns)
    response = client.post("/analyze", files={"file": ("song.wav", _silent_wav(), "audio/wav")})

    analysis = Analysis.model_validate(response.json())
    assert analysis.patterns == (pattern,)
    assert seen == [analysis.simple_chord_events]


def test_analyze_rejects_an_unknown_model(client: TestClient, fake_model: _FakeModel) -> None:
    response = client.post(
        "/analyze",
        params={"model": "nope"},
        files={"file": ("song.wav", _silent_wav(), "audio/wav")},
    )

    assert response.status_code == 422
    assert fake_model.seen_suffixes == []


def _wav_without_sound() -> bytes:
    return _silent_wav()[:44]


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("noise.mp3", bytes(range(256)) * 40),
        ("notes.wav", b"just text" * 200),
        ("empty.mp3", b""),
        ("silence.wav", _wav_without_sound()),
    ],
)
def test_analyze_says_when_a_file_is_not_audio(
    client: TestClient, fake_model: _FakeModel, name: str, data: bytes
) -> None:
    response = client.post("/analyze", files={"file": (name, data)})

    assert response.status_code == 422
    assert response.json() == {"detail": f"Couldn't read {name} as audio. Try an MP3 or WAV file."}
    assert fake_model.seen_suffixes == []


def test_analyze_requires_a_file(client: TestClient, fake_model: _FakeModel) -> None:
    assert client.post("/analyze").status_code == 422


def test_health_answers_ok_without_loading_a_model(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_model(name: str) -> None:
        raise AssertionError(f"/health loaded {name!r}")

    monkeypatch.setattr(server, "get_model", no_model)

    response = TestClient(server.app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "contracts_version": CONTRACTS_SCHEMA_VERSION}
