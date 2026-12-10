"""Shared contract types: Song, AudioClip, FrameProbs, ChordEvent, Analysis, Correction.

The only layer every other layer may depend on. Imports nothing else from `engine`.
"""

from engine.core.types import (
    Analysis,
    AudioClip,
    ChordEvent,
    Correction,
    FrameProbs,
    Song,
)

__all__ = [
    "Analysis",
    "AudioClip",
    "ChordEvent",
    "Correction",
    "FrameProbs",
    "Song",
]
