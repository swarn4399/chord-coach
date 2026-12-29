"""Why each named progression works, and what to listen for in it (ADR-0061).

The texts are fixed, and filled in with the names of the song's key. In a text, `{7}` is
the note seven semitones above the tonic, spelled for the key: in C major `{7}` is the
note G or the chord G, and `{9}m` is Am. `{sharp4}` and `{flat6}` are the thirds of II and
iv, F# and Ab in C, spelled from the scale notes they alter. The matcher ignores sevenths
and bass notes, so a text only mentions roots and the notes of plain triads.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from engine.core.types import ChordEvent, KeyStretch, Pattern, PatternName
from engine.theory.numerals import root_names
from engine.theory.patterns import PatternMatch, find_patterns


@dataclass(frozen=True)
class Explanation:
    why_it_works: str
    listen_for: str


_TEXTS: Final[dict[tuple[PatternName, str], Explanation]] = {
    ("ii-V-I", "major"): Explanation(
        "Each chord's root falls a fifth to the next: {2} to {7}, then {7} to {0}. That is one"
        " of the strongest pulls in Western music. The {11} in the {7} chord sits just a half"
        " step below {0}, so when the {0} chord arrives it feels like coming home.",
        "the {11} in the {7} chord rising to {0}.",
    ),
    ("ii-V-I", "minor"): Explanation(
        "The roots fall by fifths, {2} to {7} to {0}, just as they do in a major key. The scale"
        " of {0} minor would make the middle chord {7}m, but its {10} is raised to {11}, which"
        " turns it into {7} major. That {11} sits a half step below {0}, so it pulls home much"
        " harder than {10} would.",
        "the {11} in the {7} chord rising to {0}, and the darker {0}m it lands on.",
    ),
    ("four-chord loop", "major"): Explanation(
        "The {0} chord is home, whichever chord the song starts the loop on. {9}m, {5} and {0}"
        " all contain the note {0}, so they flow into each other. The {5} chord leads back to"
        " {0} gently, without the strong pull that {7} would give, so the loop never comes to a"
        " full stop and can go round for a whole song.",
        "the note {0}. Hold it down: it belongs to every chord except {7}.",
    ),
    ("four-chord loop", "minor"): Explanation(
        "The {0}m chord is home, whichever chord the song starts the loop on. {0}m, {8} and {3}"
        " all contain the note {3}, so they flow into each other. The {10} chord then steps up"
        " to {0}m. Its {10} is a whole step below {0}, not a half step, so the pull home is soft"
        " and the loop keeps rolling.",
        "the roots stepping up from {10} to {0} as the loop comes home.",
    ),
    ("minor plagal", "major"): Explanation(
        "Going from {5} to {0} is already a gentle way home. Changing {5} to {5}m on the way"
        " lowers its {9} to {flat6}, a note borrowed from {0} minor. That {flat6} leans down a half"
        " step to the {7} in the {0} chord, which gives the ending its wistful sound.",
        "a line falling by half steps, one note from each chord: {9}, {flat6}, {7}.",
    ),
    ("II-V-I", "major"): Explanation(
        "The scale of {0} major would make the first chord {2}m. Raising its {5} to {sharp4}"
        " turns it into {2} major, and that {sharp4} sits a half step below {7}. So {2} pulls to"
        " {7} the same way {7} pulls to {0}: two strong pulls in a row, each leading to the"
        " next.",
        "the {sharp4} in the {2} chord rising to {7}, then the {11} in the {7} chord rising to"
        " {0}.",
    ),
    ("IV-V-I", "major"): Explanation(
        "{5}, {7} and {0} are the three major chords of the key, and together they use every note"
        " of its scale. {5} moves away from home and {7} builds the tension, because its {11}"
        " sits a half step below {0}. The {0} chord releases it.",
        "the roots stepping up from {5} to {7}, then the release when the {0} chord arrives.",
    ),
    ("V-IV-I", "major"): Explanation(
        "The {7} chord usually pulls straight home to {0}. Here it steps back to {5} first, and"
        " that eases the tension, because the {5} chord already contains the note {0}. The"
        " landing is softer and more relaxed, a sound you hear all over blues and rock.",
        "the roots stepping down from {7} to {5} before the {0} chord lands.",
    ),
    ("doo-wop", "major"): Explanation(
        "The {0} chord is home. {9}m shares two of its three notes with it, {0} and {4}, so the"
        " first change is smooth. The third chord, {5} or {2}m, leads on to {7}, whose {11} sits"
        " a half step below {0} and pulls back round to the start.",
        "the {11} in the {7} chord at the end of each round, wanting to rise to {0}.",
    ),
    ("Andalusian cadence", "minor"): Explanation(
        "The roots walk down the {0} minor scale: {0}, {10}, {8}, {7}. The scale would make the"
        " last chord {7}m, but its {10} is raised to {11}, which turns it into {7} major. That"
        " {11} sits a half step below {0}, so the walk ends on a chord that wants to go back to"
        " the top.",
        "the four roots stepping down, and how the {7} chord at the bottom sounds unfinished.",
    ),
    ("double plagal", "major"): Explanation(
        "Each chord's root falls a fourth to the next: {10} to {5}, then {5} to {0}. The second"
        ' step is the gentle ending of a hymn\'s "Amen", and this pattern makes the same move'
        " twice. Unlike {7}, neither {10} nor {5} contains the {11} that pulls up to {0}, so it"
        " arrives home relaxed.",
        "the same drop twice in a row: {10} to {5}, then {5} to {0}.",
    ),
}


def explained_patterns(
    chords: Sequence[ChordEvent], keys: Sequence[KeyStretch]
) -> tuple[Pattern, ...]:
    """The named progressions in the Simple view's chords, each with its explanation."""
    patterns = []
    for match in find_patterns(chords, keys):
        explanation = explain(match)
        patterns.append(
            Pattern(
                name=match.name,
                start_time=match.start_time,
                end_time=match.end_time,
                numerals=match.numerals,
                repeats=match.repeats,
                why_it_works=explanation.why_it_works,
                listen_for=explanation.listen_for,
            )
        )
    return tuple(patterns)


def explain(match: PatternMatch) -> Explanation:
    """The explanation of a match, in the names of its key."""
    text = _TEXTS[match.name, match.key.mode]
    from_c = root_names(match.key)
    tonic = match.key.tonic_pitch_class
    names = from_c[tonic:] + from_c[:tonic]
    altered = {"sharp4": _raised(names[5]), "flat6": _lowered(names[9])}
    return Explanation(
        why_it_works=text.why_it_works.format(*names, **altered),
        listen_for=text.listen_for.format(*names, **altered),
    )


def _raised(name: str) -> str:
    return name[:-1] if name.endswith("b") else name + "#"


def _lowered(name: str) -> str:
    return name[:-1] if name.endswith("#") else name + "b"
