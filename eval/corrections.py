"""`make eval-corrections`: where the user disagreed with the model (ADR-0055).

Reads the app's library in `data/` and reports on the user's chord fixes: how many and
how much of the music they cover, whether they changed the root, the quality or both,
the most common swaps, and how often the fix was one of the model's suggestions.

A fix says only "here the user heard something else", not that the model was wrong:
the user may have misheard, or simply prefer another chord. So this is a report on
disagreements, not an accuracy score, and it never gates anything. The Isophonics set
(`make eval`) stays the only ground truth.

Which suggestion a fix took is worked out here rather than stored (ADR-0055): the fix
matches the model chord's suggestion #k, or that suggestion's Simple form for a fix
made in the Simple view, or else it came from "Other...".
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, Literal

from engine.analysis.vocab import SIMPLE_QUALITY, chord_symbol, longest_under
from engine.core.types import ChordEvent, Correction
from engine.library.repo import LIBRARY_FOLDER, Library, SongFixes

HEADING: Final = "Where you disagreed with the model. These are your fixes, not checked answers."
TOP_SWAPS: Final = 10

Kind = Literal["quality only", "root only", "both", "no change"]
Rank = Literal["#1", "#2", "#3", "Other..."]


@dataclass(frozen=True)
class Fix:
    """One fix, with the model's chord it replaced (the longest under its span)."""

    correction: Correction
    model_chord: ChordEvent


def fixes_of(songs: Sequence[SongFixes]) -> list[Fix]:
    fixes: list[Fix] = []
    for song in songs:
        for correction in song.corrections:
            span = correction.corrected
            model = longest_under(song.model_chart, span.start_time, span.end_time)
            if model is not None:
                fixes.append(Fix(correction, model))
    return fixes


def kind(correction: Correction) -> Kind:
    same_root = correction.original.root_pitch_class == correction.corrected.root_pitch_class
    same_quality = correction.original.quality == correction.corrected.quality
    if same_root:
        return "no change" if same_quality else "quality only"
    return "root only" if same_quality else "both"


def suggestion_rank(fix: Fix) -> Rank | None:
    """Which suggestion the fix took; None if the model chord had none to offer."""
    alternatives = fix.model_chord.alternatives
    if not alternatives:
        return None
    chosen = (fix.correction.corrected.root_pitch_class, fix.correction.corrected.quality)
    ranks: tuple[Rank, ...] = ("#1", "#2", "#3")
    for rank, alternative in zip(ranks, alternatives, strict=False):
        root = alternative.root_pitch_class
        if chosen in {(root, alternative.quality), (root, SIMPLE_QUALITY[alternative.quality])}:
            return rank
    return "Other..."


def report(songs: Sequence[SongFixes]) -> str:
    fixes = fixes_of(songs)
    if not fixes:
        return "No fixes yet: fix chords on the page and run this again."
    return "\n\n".join(
        [HEADING, _overview(songs, fixes), _kinds(fixes), _swaps(fixes), _suggestions(fixes)]
    )


def _overview(songs: Sequence[SongFixes], fixes: Sequence[Fix]) -> str:
    fixed_songs = sum(1 for song in songs if song.corrections)
    played = sum(e.end_time - e.start_time for song in songs for e in song.model_chart)
    fixed = sum(f.correction.corrected.end_time - f.correction.corrected.start_time for f in fixes)
    share = fixed / played if played else 0.0
    return (
        f"{len(fixes)} fixes in {fixed_songs} of {len(songs)} songs, "
        f"covering {share:.1%} of the chords' playing time."
    )


def _kinds(fixes: Sequence[Fix]) -> str:
    counts = Counter(kind(f.correction) for f in fixes)
    order: tuple[Kind, ...] = ("quality only", "root only", "both", "no change")
    rows = [(k, counts[k]) for k in order if counts[k]]
    return _table("What changed", rows, len(fixes))


def _swaps(fixes: Sequence[Fix]) -> str:
    chords = Counter(
        f"{chord_symbol(f.correction.original)} -> {chord_symbol(f.correction.corrected)}"
        for f in fixes
        if kind(f.correction) != "no change"
    )
    qualities = Counter(
        f"{f.correction.original.quality} -> {f.correction.corrected.quality}"
        for f in fixes
        if kind(f.correction) == "quality only"
    )
    sections = [_table("Most common swaps (model -> you)", chords.most_common(TOP_SWAPS))]
    if qualities:
        title = "The same, by quality, for fixes that kept the root"
        sections.append(_table(title, qualities.most_common(TOP_SWAPS)))
    return "\n\n".join(sections)


def _suggestions(fixes: Sequence[Fix]) -> str:
    ranks = [rank for f in fixes if (rank := suggestion_rank(f)) is not None]
    title = f"Did a suggestion have it? ({len(ranks)} of {len(fixes)} fixes had suggestions)"
    if not ranks:
        return f"{title}\n  none: these songs were saved before suggestions existed"
    counts = Counter(ranks)
    order: tuple[Rank, ...] = ("#1", "#2", "#3", "Other...")
    return _table(title, [(rank, counts[rank]) for rank in order], len(ranks))


def _table(title: str, rows: Sequence[tuple[str, int]], total: int | None = None) -> str:
    width = max(len(label) for label, _ in rows)
    lines = [title]
    for label, count in rows:
        share = f"  {count / total:4.0%}" if total else ""
        lines.append(f"  {label:<{width}}  {count:3d}{share}")
    return "\n".join(lines)


def main() -> int:
    if not LIBRARY_FOLDER.is_dir():
        print(f"No library at {LIBRARY_FOLDER} yet: analyse a song on the page first.")
        return 0
    print(report(Library(LIBRARY_FOLDER).song_fixes()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
