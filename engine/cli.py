"""`chord-coach analyze song.mp3`: a chord chart for an audio file, in the terminal.

The top layer beside `server` (ADR-0029): it runs `pipeline.analyze` with a registered
model, the same steps as the server's `POST /analyze` (ADR-0032), and prints the
Simple or Detailed view.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from engine.analysis.vocab import chord_symbol, simplify
from engine.core.types import ChordEvent
from engine.models.registry import MODEL_NAMES, load_model
from engine.pipeline import analyze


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
    events = analyze(args.audio, load_model(args.model)).events
    print(format_chart(events if args.detailed else simplify(events)))
    return 0


def format_chart(events: Sequence[ChordEvent]) -> str:
    """One line per chord: start time (m:ss.s), symbol, and a mark on passing chords."""
    lines = []
    for event in events:
        minutes, seconds = divmod(event.start_time, 60)
        line = f"{int(minutes)}:{seconds:04.1f}  {chord_symbol(event)}"
        lines.append(f"{line}  (passing)" if event.is_passing else line)
    return "\n".join(lines)
