"""`chord-coach analyze song.mp3`: a chord chart for an audio file, in the terminal.

The top layer beside `server` (ADR-0029): it wires a registered model, beat tracking,
`segment()` and the Simple/Detailed views together, the same pipeline the server will
expose over HTTP in task 2.1.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

import librosa

from engine.analysis.beats import detect_beats
from engine.analysis.segment import segment
from engine.analysis.vocab import chord_symbol, simplify
from engine.core.types import ChordEvent
from engine.models.registry import MODEL_NAMES, load_model

_BEAT_TRACKING_SAMPLE_RATE_HZ = 22050


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="chord-coach")
    commands = parser.add_subparsers(dest="command", required=True)
    analyze_parser = commands.add_parser("analyze", help="print a chord chart for an audio file")
    analyze_parser.add_argument("audio", type=Path)
    analyze_parser.add_argument("--model", default="btc", choices=MODEL_NAMES)
    analyze_parser.add_argument(
        "--detailed", action="store_true", help="show extensions and passing chords"
    )
    args = parser.parse_args(argv)

    if not args.audio.is_file():
        parser.error(f"no such file: {args.audio}")
    events = analyze(args.audio, args.model)
    print(format_chart(events if args.detailed else simplify(events)))
    return 0


def analyze(audio: Path, model_name: str) -> tuple[ChordEvent, ...]:
    """The Detailed chord sequence for an audio file."""
    frame_probs = load_model(model_name).predict(audio)
    samples, sample_rate_hz = librosa.load(audio, sr=_BEAT_TRACKING_SAMPLE_RATE_HZ, mono=True)
    return segment(frame_probs, detect_beats(samples, int(sample_rate_hz)))


def format_chart(events: Sequence[ChordEvent]) -> str:
    """One line per chord: start time (m:ss.s), symbol, and a mark on passing chords."""
    lines = []
    for event in events:
        minutes, seconds = divmod(event.start_time, 60)
        line = f"{int(minutes)}:{seconds:04.1f}  {chord_symbol(event)}"
        lines.append(f"{line}  (passing)" if event.is_passing else line)
    return "\n".join(lines)
