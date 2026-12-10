"""Chord label string <-> structured fields.

Only `parse_chord_label` exists yet - the piece `segment()` (task 1.3) needs to turn
a model's label string into `ChordEvent`'s pitch-class fields. The Simple/Detailed
vocabulary reducer (task 1.4, e.g. Cmaj9 -> C) is a separate, later addition to this
same module, not built ahead of need here.
"""

from __future__ import annotations

# Matches BTC's root naming (utils/mir_eval_modules.py's root_list in vendor/btc/) -
# 0=C through 11=B, the same convention core/types.py's ChordEvent.root_pitch_class
# and the Transpose seam in §5 of the roadmap use.
_ROOT_PITCH_CLASS: dict[str, int] = {
    "C": 0,
    "C#": 1,
    "D": 2,
    "D#": 3,
    "E": 4,
    "F": 5,
    "F#": 6,
    "G": 7,
    "G#": 8,
    "A": 9,
    "A#": 10,
    "B": 11,
}

# Labels meaning "no chord" (silence) or "unclassifiable" in BTC's large vocabulary.
NO_CHORD_LABELS = frozenset({"N", "X"})


def parse_chord_label(label: str) -> tuple[int, str] | None:
    """Parses a chord label like "C:maj7" or a bare root ("C", meaning "C:maj").

    Returns `(root_pitch_class, quality)`, or `None` for `NO_CHORD_LABELS` - callers
    (`segment()`) treat `None` as "no `ChordEvent` for this stretch", not an error.
    """
    if label in NO_CHORD_LABELS:
        return None
    root_name, _, quality = label.partition(":")
    quality = quality or "maj"
    return _ROOT_PITCH_CLASS[root_name], quality
