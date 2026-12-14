"""FastAPI app: `POST /analyze` turns an uploaded audio file into an `Analysis` (ADR-0032).

Runs the same `pipeline.analyze` as the CLI. Run locally with `make serve`.
"""

from __future__ import annotations

import functools
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, UploadFile

from engine.analysis.vocab import simplify
from engine.core.types import Analysis
from engine.models.base import ChordModel
from engine.models.registry import MODEL_NAMES, load_model
from engine.pipeline import analyze

app = FastAPI(title="Chord Coach")


@functools.cache
def get_model(name: str) -> ChordModel:
    """Each model is loaded once per process: BTC's checkpoint takes seconds to load."""
    return load_model(name)


@app.post("/analyze")
def analyze_upload(file: UploadFile, model: str = "btc") -> Analysis:
    """The chord chart for an uploaded audio file, in both Detailed and Simple views.

    `song_id` is a fresh id: songs aren't stored until the library exists (Slice 4).
    """
    if model not in MODEL_NAMES:
        raise HTTPException(422, f"Unknown model {model!r}; known models: {', '.join(MODEL_NAMES)}")
    chord_model = get_model(model)
    # Models read a path, and the suffix tells the decoder the format (.mp3, .wav, ...).
    suffix = Path(file.filename or "").suffix
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / f"upload{suffix}"
        with audio.open("wb") as out:
            shutil.copyfileobj(file.file, out)
        events = analyze(audio, chord_model)
    return Analysis(
        song_id=str(uuid4()),
        model_name=model,
        chord_events=events,
        simple_chord_events=simplify(events),
        created_at=datetime.now(UTC),
    )
