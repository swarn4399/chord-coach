"""The song library over HTTP: list, open, play, rename and delete saved songs (ADR-0052,
ADR-0053).

Every analysed song is saved as it is analysed: `/analyze` saves an upload with
`save_upload` and `/record` a finished recording with `save_recording`, since only
the server has a chart's beats. A mic recording's audio is kept as 16-bit FLAC; an
upload's stays on the user's device (ADR-0049).
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Final

import numpy as np
import soundfile as sf
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from numpy.typing import NDArray

from engine.core.types import Analysis, ContractModel, Song
from engine.library.repo import Library, SavedSong, Source, TitleTakenError
from engine.server.protocol import SAMPLE_RATE_HZ

LIBRARY_FOLDER: Final = Path(__file__).resolve().parents[2] / "data"


def get_library() -> Library:
    """The library in `data/` at the repo root; a dependency so tests can swap it."""
    return Library(LIBRARY_FOLDER)


LibraryDep = Annotated[Library, Depends(get_library)]


class SongListing(ContractModel):
    """A saved song as the library list shows it. A mic song has audio to play."""

    song: Song
    source: Source


class OpenedSong(ContractModel):
    """A saved song with its chart, for the page to open."""

    song: Song
    source: Source
    analysis: Analysis


class RenameSong(ContractModel):
    """A new title for a saved song; the library trims and checks it."""

    title: str


router = APIRouter()


@router.get("/songs")
def list_songs(library: LibraryDep) -> list[SongListing]:
    """Every saved song, newest first."""
    return [_listing(saved) for saved in library.list_songs()]


@router.get("/songs/{song_id}")
def open_song(song_id: str, library: LibraryDep) -> OpenedSong:
    saved, analysis = _load(library, song_id)
    return OpenedSong(song=saved.song, source=saved.source, analysis=analysis)


@router.get("/songs/{song_id}/audio")
def song_audio(song_id: str, library: LibraryDep) -> FileResponse:
    """A mic recording's audio; an uploaded song has none."""
    saved, _ = _load(library, song_id)
    if saved.audio_file is None:
        raise HTTPException(404, f"song {song_id} keeps no audio")
    return FileResponse(saved.audio_file, media_type="audio/flac")


@router.patch("/songs/{song_id}")
def rename_song(song_id: str, rename: RenameSong, library: LibraryDep) -> SongListing:
    """409 if another song has the title, 422 if it is empty or too long."""
    try:
        return _listing(library.rename_song(song_id, rename.title))
    except KeyError:
        raise HTTPException(404, f"no song {song_id}") from None
    except TitleTakenError as error:
        raise HTTPException(409, str(error)) from None
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


@router.delete("/songs/{song_id}", status_code=204)
def delete_song(song_id: str, library: LibraryDep) -> Response:
    try:
        library.delete_song(song_id)
    except KeyError:
        raise HTTPException(404, f"no song {song_id}") from None
    return Response(status_code=204)


def save_upload(
    library: Library,
    analysis: Analysis,
    beat_times: Sequence[float],
    audio: bytes,
    filename: str,
    duration_seconds: float,
) -> None:
    """Saves an uploaded file's chart, titled by its file name without the extension."""
    song = Song(
        id=analysis.song_id,
        title=Path(filename).stem or "Untitled",
        duration_seconds=duration_seconds,
        created_at=analysis.created_at,
    )
    library.save_song(song, "file", analysis, beat_times, audio)


def save_recording(
    library: Library,
    analysis: Analysis,
    beat_times: Sequence[float],
    samples: NDArray[np.float32],
) -> None:
    """Saves a finished mic recording, named by when it was made, with its audio."""
    local = analysis.created_at.astimezone()
    song = Song(
        id=analysis.song_id,
        title=f"Recording {local.day} {local:%b %Y, %H:%M}",
        duration_seconds=samples.size / SAMPLE_RATE_HZ,
        created_at=analysis.created_at,
    )
    library.save_song(song, "mic", analysis, beat_times, _flac(samples), suffix=".flac")


def _flac(samples: NDArray[np.float32]) -> bytes:
    out = io.BytesIO()
    sf.write(out, samples, SAMPLE_RATE_HZ, format="FLAC", subtype="PCM_16")
    return out.getvalue()


def _load(library: Library, song_id: str) -> tuple[SavedSong, Analysis]:
    try:
        return library.load_song(song_id)
    except KeyError:
        raise HTTPException(404, f"no song {song_id}") from None


def _listing(saved: SavedSong) -> SongListing:
    return SongListing(song=saved.song, source=saved.source)
