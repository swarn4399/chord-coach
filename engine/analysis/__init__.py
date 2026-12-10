"""Pure signal analysis: features, beats, segmentation, vocabulary, sections.

Depends only on `engine.core` types. No I/O, no knowledge of `theory` or `models`.
"""

from engine.analysis.beats import detect_beats
from engine.analysis.segment import segment
from engine.analysis.vocab import parse_chord_label

__all__ = [
    "detect_beats",
    "parse_chord_label",
    "segment",
]
