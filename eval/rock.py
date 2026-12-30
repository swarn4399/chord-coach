"""`make eval-rock`: keys and numerals against two experts' analyses (ADR-0064, ADR-0065).

The Rock Corpus has two authors' separate analyses of 200 rock songs; the 14 by the
Beatles, whom the key detector learned from, are left out. Both checks start from an
author's own chords, so chord recognition isn't tested:

1. Keys: how much of each song our detector gives the author's tonic, next to how much the
   two authors agree with each other. The corpus doesn't mark major or minor.
2. Numerals: the degree we name each chord's root from, in the author's key, against theirs.

It only reports: there is no baseline to gate on.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from engine.core.types import Key, KeyStretch
from engine.theory.key import detect_keys
from engine.theory.numerals import key_stretch, label_chords
from eval.fetch_rock import ROCK_DIR
from eval.rock_corpus import AUTHORS, RockChord, load_analyses

BEATLES: Final = frozenset(
    {
        "a_day_in_the_life",
        "a_hard_days_night",
        "eleanor_rigby",
        "help",
        "hey_jude",
        "i_saw_her_standing_there",
        "i_want_to_hold_your_hand",
        "in_my_life",
        "let_it_be",
        "norwegian_wood",
        "she_loves_you",
        "strawberry_fields_forever",
        "while_my_guitar_gently_weeps",
        "yesterday",
    }
)

_WORST: Final = 15
_DIMINISHED: Final = frozenset({"dim", "dim7", "hdim7"})
# The corpus counts from the major scale in minor keys too; we count from natural minor.
_MINOR_AS_WRITTEN: Final = {
    "III": "bIII",
    "VI": "bVI",
    "VII": "bVII",
    "#III": "III",
    "#VI": "VI",
    "#VII": "VII",
}

Stretch = tuple[float, float, int]  # start, end, tonic


@dataclass(frozen=True)
class NamedStep:
    theirs: str  # the author's degree: "bVII"
    ours: str  # as the corpus would write it
    is_chromatic: bool  # off the key's scale


def main() -> int:
    if not ROCK_DIR.is_dir():
        print("No Rock Corpus: run `make fetch-rock-corpus`.", file=sys.stderr)
        return 1
    songs = {
        name: [analyses[author] for author in AUTHORS]
        for name, analyses in load_analyses(ROCK_DIR).items()
        if name not in BEATLES
    }
    print(f"The Rock Corpus (de Clercq & Temperley, CC BY 4.0): {len(songs)} songs, no Beatles.")
    _report_keys(songs)
    _report_numerals([chords for analyses in songs.values() for chords in analyses])
    return 0


def tonic_agreement(ours: Sequence[Stretch], theirs: Sequence[Stretch]) -> float:
    """The share of the time both cover in which they give the same tonic."""
    same = both = 0.0
    for start, end, tonic in ours:
        for other_start, other_end, other_tonic in theirs:
            overlap = min(end, other_end) - max(start, other_start)
            if overlap > 0:
                both += overlap
                same += overlap * (tonic == other_tonic)
    return same / both if both else 0.0


def named_steps(chords: Sequence[RockChord]) -> list[NamedStep]:
    """The degree each chord is named from, by the author and by us in the author's key.

    Left out: chords either names as applied (V7/ii), and diminished chords, which we name
    from their leading tone on purpose.
    """
    events = [chord.event for chord in chords]
    detected = detect_keys(events)
    keys = [_authors_key(chord, detected) for chord in chords]
    steps = []
    for chord, label, stretch in zip(chords, label_chords(events, keys), keys, strict=True):
        if chord.is_applied or "/" in label.numeral or chord.event.quality in _DIMINISHED:
            continue
        ours = _as_written(label.numeral, stretch.key)
        steps.append(NamedStep(chord.step, ours, label.numeral[0] in "♭♯"))
    return steps


def _authors_key(chord: RockChord, detected: Sequence[KeyStretch]) -> KeyStretch:
    """The author's key at a chord: minor if we hear minor on their tonic, else major."""
    start, end = chord.event.start_time, chord.event.end_time
    minor = Key(tonic_pitch_class=chord.tonic, mode="minor")
    is_minor = any(k.start_time <= start < k.end_time and k.key == minor for k in detected)
    key = minor if is_minor else Key(tonic_pitch_class=chord.tonic, mode="major")
    return key_stretch(start, end, key)


def _as_written(numeral: str, key: Key) -> str:
    """Our numeral's degree as the corpus would write it: "♯vi7" in a minor key is "VI"."""
    accidental = {"♭": "b", "♯": "#"}.get(numeral[0], "")
    match = re.match("[iIvV]+", numeral.lstrip("♭♯"))
    assert match is not None  # every numeral has a degree
    step = accidental + match[0].upper()
    return _MINOR_AS_WRITTEN.get(step, step) if key.mode == "minor" else step


def _report_keys(songs: Mapping[str, Sequence[Sequence[RockChord]]]) -> None:
    ours: dict[str, float] = {}
    between_authors = []
    for name, analyses in songs.items():
        theirs = [[(c.event.start_time, c.event.end_time, c.tonic) for c in a] for a in analyses]
        found = [
            [(k.start_time, k.end_time, k.key.tonic_pitch_class) for k in detect_keys(events)]
            for events in ([chord.event for chord in chords] for chords in analyses)
        ]
        shares = [tonic_agreement(f, t) for f, t in zip(found, theirs, strict=True)]
        ours[name] = sum(shares) / len(shares)
        between_authors.append(tonic_agreement(*theirs))
    print("\nKeys: the same tonic, share of each song's time, mean over songs")
    print(f"  the two authors with each other  {sum(between_authors) / len(songs):.3f}")
    print(f"  our detector with an author      {sum(ours.values()) / len(songs):.3f}")
    print("  furthest from the authors:")
    for name, share in sorted(ours.items(), key=lambda song: song[1])[:_WORST]:
        print(f"    {name:<36} {share:.3f}")


def _report_numerals(analyses: Sequence[Sequence[RockChord]]) -> None:
    steps = [step for chords in analyses for step in named_steps(chords)]
    print("\nNumerals: the same degree of the scale, share of chords")
    for title, chosen in (
        ("all", steps),
        ("off the key's scale", [step for step in steps if step.is_chromatic]),
    ):
        same = sum(step.theirs == step.ours for step in chosen)
        print(f"  {title:<20} {same / len(chosen):.3f}  ({same} of {len(chosen)})")
    differing = Counter((s.theirs, s.ours) for s in steps if s.theirs != s.ours)
    for (theirs, ours), count in differing.most_common():
        print(f"    they wrote {theirs:<5} we wrote {ours:<5} {count}")


if __name__ == "__main__":
    raise SystemExit(main())
