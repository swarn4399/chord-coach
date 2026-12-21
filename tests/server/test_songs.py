"""Task 4.4's gate: songs are saved as they are analysed and reopen after a restart
(ADR-0052); 4.4b's, renaming them (ADR-0053); and 4.5's, fixing their chords (ADR-0054).
Fake models keep it fast; each test gets a temporary library (conftest)."""

from __future__ import annotations

import io
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from numpy.typing import NDArray

from engine.core.types import Analysis
from engine.library.repo import Library
from engine.server import app as server
from engine.server.songs import OpenedSong, SongListing, get_library
from tests.server.fake_model import FakeModel, fake_model_in_app

START = {
    "type": "start",
    "protocol_version": 2,
    "clip": {"sample_rate_hz": 22050, "channels": 1, "source": "mic"},
}
STOP = {"type": "stop"}


@pytest.fixture
def fake_model(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeModel]:
    """The model for both uploads and recordings."""
    with fake_model_in_app() as model:
        monkeypatch.setattr(server, "get_model", lambda name: model)
        yield model


@pytest.fixture
def client() -> TestClient:
    return TestClient(server.app)


def _samples(seconds: float = 6.0) -> NDArray[np.float32]:
    t = np.arange(int(seconds * 22050)) / 22050
    return (0.5 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def _wav() -> bytes:
    out = io.BytesIO()
    sf.write(out, _samples(), 22050, format="WAV", subtype="PCM_16")
    return out.getvalue()


def _upload(client: TestClient, data: bytes) -> Analysis:
    response = client.post("/analyze", files={"file": ("let_it_be.wav", data, "audio/wav")})
    assert response.status_code == 200
    return Analysis.model_validate(response.json())


def _record(client: TestClient, samples: NDArray[np.float32]) -> Analysis:
    with client.websocket_connect("/record") as ws:
        ws.send_json(START)
        if samples.size:
            ws.send_bytes(samples.astype("<f4").tobytes())
        ws.send_json(STOP)
        reply = ws.receive_json()
    assert reply["type"] == "stopped"
    return Analysis.model_validate(reply["analysis"])


def _listed(client: TestClient) -> list[SongListing]:
    return [SongListing.model_validate(item) for item in client.get("/songs").json()]


@pytest.mark.usefixtures("fake_model")
def test_an_uploaded_song_reopens_after_a_restart(client: TestClient, tmp_path: Path) -> None:
    analysis = _upload(client, _wav())
    # A new Library on the same folder, as after restarting the server.
    server.app.dependency_overrides[get_library] = lambda: Library(tmp_path / "library")

    [listed] = _listed(client)
    opened = OpenedSong.model_validate(client.get(f"/songs/{analysis.song_id}").json())

    assert listed.song.id == analysis.song_id
    assert listed.source == "file"
    assert listed.song.title == "let_it_be"
    assert listed.song.duration_seconds == pytest.approx(6.0)
    assert opened.analysis == analysis
    assert opened.analysis.chord_events


def test_a_file_uploaded_again_gets_its_saved_chart_without_the_model(
    client: TestClient, fake_model: FakeModel
) -> None:
    first = _upload(client, _wav())
    again = _upload(client, _wav())

    assert again == first
    assert len(fake_model.seconds) == 1
    assert len(_listed(client)) == 1


@pytest.mark.usefixtures("fake_model")
def test_a_finished_recording_is_saved_with_its_audio(client: TestClient) -> None:
    samples = _samples()

    analysis = _record(client, samples)

    [listed] = _listed(client)
    assert listed.song.id == analysis.song_id
    assert listed.source == "mic"
    assert listed.song.title.startswith("Recording ")
    response = client.get(f"/songs/{analysis.song_id}/audio")
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/flac"
    played, rate = sf.read(io.BytesIO(response.content), dtype="float32")
    assert rate == 22050
    np.testing.assert_allclose(played, samples, atol=1 / 32768)


@pytest.mark.usefixtures("fake_model")
def test_an_empty_recording_is_not_saved(client: TestClient) -> None:
    _record(client, np.zeros(0, dtype=np.float32))

    assert _listed(client) == []


@pytest.mark.usefixtures("fake_model")
def test_deleting_a_song_removes_it_and_its_audio(client: TestClient, library: Library) -> None:
    analysis = _record(client, _samples())
    [saved] = library.list_songs()

    assert client.delete(f"/songs/{analysis.song_id}").status_code == 204

    assert _listed(client) == []
    assert client.get(f"/songs/{analysis.song_id}").status_code == 404
    assert saved.audio_file is not None
    assert not saved.audio_file.exists()


@pytest.mark.usefixtures("fake_model")
def test_unknown_songs_and_an_uploads_audio_are_not_found(client: TestClient) -> None:
    upload = _upload(client, _wav())

    assert client.get("/songs/no-such-song").status_code == 404
    assert client.get("/songs/no-such-song/audio").status_code == 404
    assert client.delete("/songs/no-such-song").status_code == 404
    assert client.get(f"/songs/{upload.song_id}/audio").status_code == 404


@pytest.mark.usefixtures("fake_model")
def test_a_renamed_song_keeps_its_title_after_a_restart(client: TestClient, tmp_path: Path) -> None:
    analysis = _record(client, _samples())

    response = client.patch(f"/songs/{analysis.song_id}", json={"title": " Help!, take 2 "})
    server.app.dependency_overrides[get_library] = lambda: Library(tmp_path / "library")

    assert response.status_code == 200
    assert SongListing.model_validate(response.json()).song.title == "Help!, take 2"
    [listed] = _listed(client)
    assert listed.song.title == "Help!, take 2"


@pytest.mark.usefixtures("fake_model")
def test_a_rename_is_refused_with_the_reason(client: TestClient) -> None:
    upload = _upload(client, _wav())
    recording = _record(client, _samples())
    url = f"/songs/{recording.song_id}"

    taken = client.patch(url, json={"title": "LET_IT_BE"})
    empty = client.patch(url, json={"title": "  "})
    unknown = client.patch("/songs/no-such-song", json={"title": "Help!"})

    assert taken.status_code == 409
    assert taken.json()["detail"] == "A song called 'LET_IT_BE' already exists"
    assert empty.status_code == 422
    assert unknown.status_code == 404
    assert {listed.song.id for listed in _listed(client)} == {upload.song_id, recording.song_id}


def _fix(client: TestClient, song_id: str, **changes: object) -> OpenedSong:
    fix = {"start_time": 0.0, "end_time": 6.0, "root_pitch_class": 9, "quality": "min"}
    response = client.post(f"/songs/{song_id}/corrections", json=fix | changes)
    assert response.status_code == 200, response.text
    return OpenedSong.model_validate(response.json())


@pytest.mark.usefixtures("fake_model")
def test_a_fix_comes_back_with_the_chart_and_stays_after_a_restart(
    client: TestClient, tmp_path: Path
) -> None:
    # The fake model hears one C from 0 to 6 seconds; the user says it's Am.
    analysis = _upload(client, _wav())

    fixed = _fix(client, analysis.song_id)
    server.app.dependency_overrides[get_library] = lambda: Library(tmp_path / "library")
    reopened = OpenedSong.model_validate(client.get(f"/songs/{analysis.song_id}").json())

    assert reopened == fixed
    [correction] = fixed.corrections
    assert (correction.original.root_pitch_class, correction.original.quality) == (0, "maj")
    [chord] = fixed.analysis.chord_events
    assert (chord.root_pitch_class, chord.quality, chord.id) == (9, "min", correction.id)
    [simple] = fixed.analysis.simple_chord_events
    assert (simple.root_pitch_class, simple.quality) == (9, "min")


@pytest.mark.usefixtures("fake_model")
def test_undoing_a_fix_brings_back_the_models_chart(client: TestClient) -> None:
    analysis = _upload(client, _wav())
    [correction] = _fix(client, analysis.song_id).corrections

    response = client.delete(f"/songs/{analysis.song_id}/corrections/{correction.id}")

    assert response.status_code == 200
    undone = OpenedSong.model_validate(response.json())
    assert undone.analysis == analysis
    assert undone.corrections == ()


@pytest.mark.usefixtures("fake_model")
def test_an_impossible_fix_is_refused_and_unknown_songs_and_fixes_are_not_found(
    client: TestClient,
) -> None:
    analysis = _upload(client, _wav())
    fix = {"start_time": 0.0, "end_time": 6.0, "root_pitch_class": 9, "quality": "minor"}

    bad_quality = client.post(f"/songs/{analysis.song_id}/corrections", json=fix)
    no_song = client.post("/songs/no-such-song/corrections", json=fix | {"quality": "min"})
    no_fix = client.delete(f"/songs/{analysis.song_id}/corrections/no-such-fix")

    assert bad_quality.status_code == 422
    assert "minor" in bad_quality.json()["detail"]
    assert no_song.status_code == 404
    assert no_fix.status_code == 404
