"""The `ChordModel` protocol: audio file in, per-frame chord probabilities out.

Every chord recognition backend (`btc.py`, later `chordino.py`) implements this.
Nothing outside `engine/models/` should import a concrete model directly - go through
this protocol (and, once more than one model exists, the registry) instead, per
CLAUDE.md's architecture rules.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from engine.core.types import FrameProbs


class ChordModel(Protocol):
    """A chord recognition backend.

    `name` identifies the model in `FrameProbs.model_name` and, later, the eval
    harness's per-model scores (ADR-0009). `predict` takes a path rather than raw
    samples: Slice 1's scope is file-based analysis (ADR-0002's capture-in-the-browser
    split and the WS protocol are Slice 3 concerns, not this protocol's).
    """

    name: str

    def predict(self, audio_path: Path) -> FrameProbs: ...
