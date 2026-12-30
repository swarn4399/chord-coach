"""Roman numerals and key-aware spelling for chords (ADR-0059).

A chord is read against the key stretch it starts in:

- Its root's place above the tonic gives the degree. A root on the key's scale takes
  that degree plainly; in minor the scale is natural minor, plus the raised leading
  tone (so E major in A minor is V, and G#dim is vii°). A chromatic root is named from
  a neighbouring degree, the one musicians use for that step in every key (ADR-0065,
  `_CHROMATIC`): Db is bII in C, and F# is #VI in A minor. A diminished-family chord (a
  leading-tone chord) always raises the degree below: C#dim7 in C is #i°7.
- A root is spelled as its degree, or from the other neighbour if that takes fewer
  accidentals: B in Bb is bII, but not spelled Cb.
- Case shows the triad (upper: major, augmented, dominant, suspended; lower: minor,
  diminished), and the suffix only the seventh (`QUALITY_NUMERALS`): G13 is V7, C6 is I.
- An applied chord names what the next chord confirms (ADR-0059): a chromatic major or
  dominant chord whose root is a 5th above the next chord's root is V/x, and a
  chromatic diminished-family chord a semitone below it is vii°/x, when that root is a
  scale degree other than the tonic whose triad isn't diminished. x is that degree's
  own numeral, whatever the next chord is, so E7 A7 D7 G7 C reads V7/vi V7/ii V7/V V7 I.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from engine.core.types import ChordEvent, ChordLabel, Key, KeyStretch
from engine.theory.chords import chord_notes

_LETTERS: Final = "CDEFGAB"
_LETTER_PITCHES: Final = (0, 2, 4, 5, 7, 9, 11)
_NUMERALS: Final = ("I", "II", "III", "IV", "V", "VI", "VII")

# Semitones above the tonic of each degree, and its diatonic triad's numeral case.
_SCALES: Final = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10)}
_TRIADS: Final = {
    "major": ("I", "ii", "iii", "IV", "V", "vi", "vii°"),
    "minor": ("i", "ii°", "III", "iv", "V", "VI", "VII"),
}
_LEADING_TONE: Final = 11  # raised 7th: diatonic in minor too

# Semitones above the tonic of each chromatic step -> its degree (0-6), lowered or raised.
_CHROMATIC: Final = {
    "major": {1: (1, -1), 3: (2, -1), 6: (4, -1), 8: (5, -1), 10: (6, -1)},
    "minor": {1: (1, -1), 4: (2, 1), 6: (4, -1), 9: (5, 1)},
}

# The tonic's spelling: the fewer accidentals; F# major and D# minor on the 6-6 ties.
_TONIC_NAMES: Final = {
    "major": ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"),
    "minor": ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B"),
}

# Per quality: upper case (True) or lower, and the suffix after the numeral.
QUALITY_NUMERALS: Final[dict[str, tuple[bool, str]]] = {
    "maj": (True, ""),
    "min": (False, ""),
    "dim": (False, "°"),
    "aug": (True, "+"),
    "sus2": (True, "sus2"),
    "sus4": (True, "sus4"),
    "maj6": (True, ""),
    "min6": (False, ""),
    "7": (True, "7"),
    "maj7": (True, "maj7"),
    "min7": (False, "7"),
    "minmaj7": (False, "maj7"),
    "dim7": (False, "°7"),
    "hdim7": (False, "ø7"),
    "9": (True, "7"),
    "maj9": (True, "maj7"),
    "min9": (False, "7"),
    "11": (True, "7"),
    "min11": (False, "7"),
    "13": (True, "7"),
    "maj13": (True, "maj7"),
    "min13": (False, "7"),
}
_DOMINANTS: Final = frozenset({"maj", "7", "9", "11", "13"})
_DIMINISHED: Final = frozenset({"dim", "dim7", "hdim7"})


def root_names(key: Key) -> tuple[str, ...]:
    """How each pitch class (0=C ... 11=B) is usually spelled in a key: Db, not C#, in F minor."""
    return tuple(_root_name(key, pitch, "maj") for pitch in range(12))


def key_stretch(start_time: float, end_time: float, key: Key) -> KeyStretch:
    """A key stretch with its spellings."""
    return KeyStretch(start_time=start_time, end_time=end_time, key=key, root_names=root_names(key))


def label_chords(
    events: Sequence[ChordEvent], keys: Sequence[KeyStretch]
) -> tuple[ChordLabel, ...]:
    """Each chord's spelled root and numeral, in its key stretch; empty without keys."""
    if not keys:
        return ()
    labels = []
    for index, event in enumerate(events):
        key = _key_at(keys, event.start_time)
        following = events[index + 1] if index + 1 < len(events) else None
        labels.append(_label(event, key, following))
    return tuple(labels)


def _label(event: ChordEvent, key: Key, following: ChordEvent | None) -> ChordLabel:
    degree, raise_by = _degree(key, event.root_pitch_class, event.quality)
    root_name = _root_name(key, event.root_pitch_class, event.quality)
    upper, suffix = QUALITY_NUMERALS[event.quality]
    applied = _applied(event, key, following) if _is_chromatic(event, key) else None
    if applied is not None:
        return ChordLabel(root_name=root_name, numeral=applied)
    numeral = _NUMERALS[degree] if upper else _NUMERALS[degree].lower()
    # vii° on the raised 7th is diatonic in minor, so it goes unmarked; B major in C minor is #VII.
    leading_tone = (
        key.mode == "minor" and (degree, raise_by) == (6, 1) and event.quality in _DIMINISHED
    )
    accidental = "" if leading_tone else {-1: "♭", 0: "", 1: "♯"}[raise_by]
    return ChordLabel(root_name=root_name, numeral=accidental + numeral + suffix)


def _degree(key: Key, pitch: int, quality: str) -> tuple[int, int]:
    """The degree (0-6) a root is named from, and -1, 0 or 1 for lowered, plain or raised."""
    scale = _SCALES[key.mode]
    above = (pitch - key.tonic_pitch_class) % 12
    if above in scale:
        return scale.index(above), 0
    if key.mode == "minor" and above == _LEADING_TONE:
        return 6, 1
    if quality in _DIMINISHED:
        return scale.index(above - 1), 1
    return _CHROMATIC[key.mode][above]


def _root_name(key: Key, pitch: int, quality: str) -> str:
    """A chord root's name: as its degree, unless the other neighbour's is simpler."""
    degree, raise_by = _degree(key, pitch, quality)
    name = _spell(key, degree, raise_by)
    leading_tone = (pitch - key.tonic_pitch_class) % 12 == _LEADING_TONE
    if raise_by == 0 or quality in _DIMINISHED or leading_tone:
        return name
    other = _spell(key, degree + raise_by, -raise_by)
    return other if len(other) < len(name) else name


def _spell(key: Key, degree: int, raise_by: int) -> str:
    """The note name of a degree of the key, raised or lowered by a semitone."""
    tonic_name = _TONIC_NAMES[key.mode][key.tonic_pitch_class]
    letter = (_LETTERS.index(tonic_name[0]) + degree) % 7
    pitch = (key.tonic_pitch_class + _SCALES[key.mode][degree] + raise_by) % 12
    offset = (pitch - _LETTER_PITCHES[letter] + 6) % 12 - 6  # -2 ... 2
    return _LETTERS[letter] + ("#" * offset if offset > 0 else "b" * -offset)


def _is_chromatic(event: ChordEvent, key: Key) -> bool:
    """Whether any note of the chord is off the key's scale (the leading tone counts in minor)."""
    scale = {(key.tonic_pitch_class + step) % 12 for step in _SCALES[key.mode]}
    if key.mode == "minor":
        scale.add((key.tonic_pitch_class + _LEADING_TONE) % 12)
    return not chord_notes(event) <= scale


def _applied(event: ChordEvent, key: Key, following: ChordEvent | None) -> str | None:
    """V/x or vii°/x when the next chord's root confirms it, else None."""
    if following is None:
        return None
    target = (following.root_pitch_class - key.tonic_pitch_class) % 12
    scale = _SCALES[key.mode]
    if target not in scale or target == 0:
        return None
    goal = _TRIADS[key.mode][scale.index(target)]
    if goal.endswith("°"):
        return None
    step = (following.root_pitch_class - event.root_pitch_class) % 12
    _, suffix = QUALITY_NUMERALS[event.quality]
    if event.quality in _DOMINANTS and step == 5:
        return f"V{suffix}/{goal}"
    if event.quality in _DIMINISHED and step == 1:
        return f"vii{suffix}/{goal}"
    return None


def _key_at(keys: Sequence[KeyStretch], time: float) -> Key:
    """The key of the stretch a time falls in; the first before it, the last after it."""
    current = keys[0].key
    for stretch in keys:
        if stretch.start_time <= time:
            current = stretch.key
    return current
