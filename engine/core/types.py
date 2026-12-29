"""Shared contract types: Song, AudioClip, FrameProbs, ChordEvent (with its ChordAlternatives),
Section, Key, KeyStretch, ChordLabel, Pattern, Analysis, Correction.

The only layer every other layer may depend on (see the layer rule in CLAUDE.md). Every
type here is a frozen, schema-strict pydantic model: once built, an instance can't be
silently mutated, and an unrecognized field is a validation error, not a typo that slips
through. Changing the shape of anything in this module is a contract change under
CLAUDE.md's Contract rules - it needs an ADR and a bump to CONTRACTS_SCHEMA_VERSION.

See docs/decisions/0020-core-contract-types.md for the design choices behind these
shapes, in particular why ChordEvent stores a pitch class rather than a note-name string.
"""

from __future__ import annotations

from datetime import datetime
from typing import Final, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Bump this whenever any type in this module changes shape. There is no migration
# framework yet (ADR-0015), so for now this is a marker that something here changed,
# tracked via ADRs per CLAUDE.md's Contract rules - not a machine-readable migration.
CONTRACTS_SCHEMA_VERSION: Final[int] = 7


def _new_id() -> str:
    return str(uuid4())


class ContractModel(BaseModel):
    """Base for every type in this module: frozen, and strict about unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Song(ContractModel):
    """One piece of audio the user wants a chord chart for."""

    id: str = Field(default_factory=_new_id)
    title: str = Field(min_length=1)
    duration_seconds: float = Field(ge=0)
    created_at: datetime


class AudioClip(ContractModel):
    """Metadata describing a captured or uploaded audio clip.

    The waveform itself travels separately as a binary WebSocket frame (ADR-0002,
    ADR-0003) - this is the header that goes alongside it, not the samples.
    """

    sample_rate_hz: int = Field(gt=0)
    channels: Literal[1] = 1
    source: Literal["mic", "file", "display_capture"]
    duration_seconds: float | None = Field(default=None, ge=0)


class FrameProbs(ContractModel):
    """A chord model's raw per-frame output: one probability row per analysis frame.

    This is what a ChordModel implementation (ADR-0009) returns before segmentation;
    segment() (task 1.3) turns this into a ChordEvent sequence.
    """

    model_name: str = Field(min_length=1)
    frame_times: tuple[float, ...] = Field(min_length=1)
    vocabulary: tuple[str, ...] = Field(min_length=1)
    probabilities: tuple[tuple[float, ...], ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_shape(self) -> FrameProbs:
        if len(self.probabilities) != len(self.frame_times):
            raise ValueError("probabilities must have one row per frame_times entry")
        vocab_size = len(self.vocabulary)
        for row in self.probabilities:
            if len(row) != vocab_size:
                raise ValueError("each probabilities row must have one column per vocabulary entry")
        return self


class ChordAlternative(ContractModel):
    """A runner-up label for a ChordEvent: what the model rated next best over its span.

    `probability` is the model's mean probability for this label over the event's
    frames. Offered as a suggestion when the user fixes the chord (ADR-0054).
    """

    root_pitch_class: int = Field(ge=0, le=11)
    quality: str = Field(min_length=1)
    probability: float = Field(ge=0, le=1)


class ChordEvent(ContractModel):
    """One segmented, labeled chord span.

    The root is a pitch class (0=C ... 11=B), not a note-name string, so transposition
    (a future milestone per §5 of the roadmap) is exact integer arithmetic rather than
    string parsing. Note-name spelling (C# vs Db) is a theory-layer concern (Slice 5),
    not this type's job.
    """

    id: str = Field(default_factory=_new_id)
    start_time: float = Field(ge=0)
    end_time: float = Field(gt=0)
    root_pitch_class: int = Field(ge=0, le=11)
    # The controlled taxonomy is analysis/vocab.py's QUALITIES (ADR-0026); typed as str
    # here so it can grow without a contract change. Kept lowercase to avoid
    # "Maj7"/"maj7" duplicates.
    quality: str = Field(min_length=1)
    bass_pitch_class: int | None = Field(default=None, ge=0, le=11)
    is_passing: bool = False
    confidence: float | None = Field(default=None, ge=0, le=1)
    # Up to three runner-up labels, most likely first; empty for a chord the user fixed,
    # or one saved before contract v4 (ADR-0054).
    alternatives: tuple[ChordAlternative, ...] = Field(default=(), max_length=3)

    @model_validator(mode="after")
    def _check_time_order(self) -> ChordEvent:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be greater than start_time")
        return self

    @model_validator(mode="after")
    def _normalize_quality(self) -> ChordEvent:
        if self.quality != self.quality.lower():
            object.__setattr__(self, "quality", self.quality.lower())
        return self


class Section(ContractModel):
    """One stretch of a song, lettered by what it repeats: "A A B A" (ADR-0045).

    Sections with the same label have (mostly) the same chords. Letters go in order of
    first appearance; they don't say which part is the verse or the chorus.
    """

    label: str = Field(min_length=1)
    start_time: float = Field(ge=0)
    end_time: float = Field(gt=0)

    @model_validator(mode="after")
    def _check_time_order(self) -> Section:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be greater than start_time")
        return self


class Key(ContractModel):
    """A major or minor key: its tonic as a pitch class (0=C ... 11=B), and its mode."""

    tonic_pitch_class: int = Field(ge=0, le=11)
    mode: Literal["major", "minor"]


class KeyStretch(ContractModel):
    """A stretch of a song in one key, worked out from its chords (ADR-0057).

    A song's stretches are time-ordered and back to back: each runs from its first
    chord to the next stretch, the last to the end of the last chord. `root_names` is how
    each pitch class (0=C ... 11=B) is usually spelled in the key (ADR-0059): the page
    names chords that aren't in the chart (the fix panel's) with it.
    """

    start_time: float = Field(ge=0)
    end_time: float = Field(gt=0)
    key: Key
    root_names: tuple[str, ...] = Field(min_length=12, max_length=12)

    @model_validator(mode="after")
    def _check_time_order(self) -> KeyStretch:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be greater than start_time")
        return self


class ChordLabel(ContractModel):
    """How a chord reads in its key stretch (ADR-0059): its root spelled for the key
    ("Db", not "C#", in F minor) and its Roman numeral ("bVII", "V7/V")."""

    root_name: str = Field(min_length=1)
    numeral: str = Field(min_length=1)


PatternName = Literal[
    "ii-V-I",
    "II-V-I",
    "IV-V-I",
    "V-IV-I",
    "four-chord loop",
    "doo-wop",
    "Andalusian cadence",
    "double plagal",
    "minor plagal",
]


class Pattern(ContractModel):
    """A named chord progression in the Simple view, with why it works (ADR-0060, ADR-0062).

    It is played `repeats` times in a row from `start_time` to `end_time`, inside one key
    stretch; `numerals` are one pass's plain triads. Two patterns may share one chord.
    """

    name: PatternName
    start_time: float = Field(ge=0)
    end_time: float = Field(gt=0)
    numerals: tuple[str, ...] = Field(min_length=1)
    repeats: int = Field(ge=1)
    why_it_works: str = Field(min_length=1)
    listen_for: str = Field(min_length=1)

    @model_validator(mode="after")
    def _check_time_order(self) -> Pattern:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be greater than start_time")
        return self


class Analysis(ContractModel):
    """The derived chord chart for a Song: a sequence of ChordEvents from one model run.

    `chord_events` is the Detailed view: the full chord vocabulary. `simple_chord_events`
    is the Simple view, `analysis.vocab.simplify(chord_events)`, sent alongside so the
    web toggle is instant and the reduction rules live only in Python (ADR-0037).
    `sections` splits a finished chart into repeated parts (ADR-0045); it is empty on a
    live chart that is still growing. `keys` follows the song's key changes (ADR-0057):
    empty on a live chart, or when there are no chords to judge by. `chord_labels` and
    `simple_chord_labels` read each chord of a view in its key (ADR-0059), one per chord
    in the same order, or empty with no keys. `patterns` are the named progressions in the
    Simple view, in time order, and empty with no keys too. All are derived data, recomputed
    from the chords rather than stored.
    """

    id: str = Field(default_factory=_new_id)
    song_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    chord_events: tuple[ChordEvent, ...]
    simple_chord_events: tuple[ChordEvent, ...]
    sections: tuple[Section, ...]
    keys: tuple[KeyStretch, ...]
    chord_labels: tuple[ChordLabel, ...]
    simple_chord_labels: tuple[ChordLabel, ...]
    patterns: tuple[Pattern, ...]
    created_at: datetime

    @model_validator(mode="after")
    def _check_labels(self) -> Analysis:
        for labels, events in (
            (self.chord_labels, self.chord_events),
            (self.simple_chord_labels, self.simple_chord_events),
        ):
            if labels and len(labels) != len(events):
                raise ValueError("chord labels must be empty or one per chord")
        return self


class Correction(ContractModel):
    """A user's correction to one ChordEvent in an Analysis.

    Stored apart from the chart itself (ADR-0008) so the model's original output is
    never overwritten. Wraps the original and corrected ChordEvent snapshots rather than
    duplicating their fields, so there is exactly one definition of "what a chord event
    looks like".
    """

    id: str = Field(default_factory=_new_id)
    analysis_id: str = Field(min_length=1)
    original: ChordEvent
    corrected: ChordEvent
    created_at: datetime
    note: str | None = None
