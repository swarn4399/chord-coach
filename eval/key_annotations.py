"""The Isophonics key annotations, and the chords they're paired with (ADR-0057).

Each song keeps its annotated key stretches in time order. A stretch in a mode other
than major or minor (Get Back's A mixolydian) has `key=None`: the detector only answers
major or minor, and `mir_eval.key` can't score modes, so that time isn't scored; nor is
"Silence" or "Key N", which aren't stretches at all here.

A song's chords are read with `mir_eval.chord.encode`, which knows every Harte spelling
in the annotations, so a Db or a `D:7(#9)` keeps its exact notes. The few labels it
rejects (`D:6` and the like, 0.4% of the playing time) are skipped, and their time is
counted.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import mir_eval

from engine.core.types import Key
from engine.theory.key import NoteSpan
from eval.songs import ANNOTATIONS_DIR

CHORDLAB_DIR: Final = ANNOTATIONS_DIR / "chordlab"
KEYLAB_DIR: Final = ANNOTATIONS_DIR / "keylab"


@dataclass(frozen=True)
class AnnotatedStretch:
    start_time: float
    end_time: float
    label: str  # as annotated: "E", "A:minor", "G:mixolydian"
    key: Key | None  # None: a mode other than major or minor


@dataclass(frozen=True)
class AnnotatedSong:
    artist: str
    name: str  # the .lab file's name, without the extension
    chordlab: Path
    stretches: tuple[AnnotatedStretch, ...]
    chords: tuple[NoteSpan, ...]
    skipped_seconds: float  # chords mir_eval can't read
    chord_seconds: float

    @property
    def album(self) -> str:
        """The album folder the chords sit in; the White Album's two CDs are one album."""
        return re.sub(r"CD\d", "", self.chordlab.parent.name)

    @property
    def changes(self) -> int:
        """How many times the annotated key changes."""
        return max(len(self.stretches) - 1, 0)


def load_songs(keylab_dir: Path = KEYLAB_DIR) -> list[AnnotatedSong]:
    """Every song with both a key and a chord annotation, by artist, then file path."""
    songs = []
    for keylab in sorted(keylab_dir.rglob("*.lab")):
        artist = keylab.relative_to(keylab_dir).parts[0]
        # Carole King's keys sit one folder deeper than her chords, so pair by file name.
        [chordlab] = (keylab_dir.parent / "chordlab" / artist).rglob(keylab.name)
        chords, skipped, total = read_chords(chordlab)
        songs.append(
            AnnotatedSong(
                artist=artist,
                name=keylab.stem,
                chordlab=chordlab,
                stretches=read_stretches(keylab.read_text(encoding="utf-8").splitlines()),
                chords=chords,
                skipped_seconds=skipped,
                chord_seconds=total,
            )
        )
    return songs


def read_stretches(lines: Sequence[str]) -> tuple[AnnotatedStretch, ...]:
    """The annotated keys in time order; a key repeated across a silence is one stretch."""
    stretches: list[AnnotatedStretch] = []
    for line in lines:
        fields = line.split()
        if len(fields) != 4 or fields[2] != "Key" or fields[3] == "N":
            continue
        start, end, label = float(fields[0]), float(fields[1]), fields[3]
        if stretches and stretches[-1].label == label:
            start = stretches.pop().start_time
        stretches.append(AnnotatedStretch(start, end, label, parse_key(label)))
    return tuple(stretches)


def parse_key(label: str) -> Key | None:
    """ "E" is E major, "A:minor" A minor, "Cb" B major; other modes give None."""
    root, _, mode = label.partition(":")
    if mode not in ("", "minor"):
        return None
    tonic = mir_eval.chord.pitch_class_to_semitone(root) % 12
    return Key(tonic_pitch_class=tonic, mode="minor" if mode else "major")


def read_chords(chordlab: Path) -> tuple[tuple[NoteSpan, ...], float, float]:
    """The annotated chords' notes, the seconds skipped, and the seconds of chords."""
    intervals, labels = mir_eval.io.load_labeled_intervals(str(chordlab))
    chords = []
    skipped = total = 0.0
    for (start, end), label in zip(intervals, labels, strict=True):
        seconds = float(end - start)
        try:
            root, notes, _bass = mir_eval.chord.encode(label)
        except mir_eval.chord.InvalidChordException:
            skipped += seconds
            total += seconds
            continue
        if root < 0:  # N or X: no chord
            continue
        total += seconds
        pitches = frozenset((root + int(interval)) % 12 for interval in notes.nonzero()[0])
        chords.append(NoteSpan(float(start), float(end), int(root), pitches))
    return tuple(chords), skipped, total
