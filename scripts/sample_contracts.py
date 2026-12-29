"""One realistic example instance of each core contract type, protocol message and
`/songs` response.

Used by scripts/gen_types.py to generate web/src/api/generated-fixtures.ts: real
pydantic-validated data, embedded as a TypeScript literal and annotated with the
matching generated interface, so `tsc` catches it if the two ever disagree. This is
the "round-trip" task 0.5's gate names: Python -> JSON -> TS type-check.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel

from engine.core.types import (
    Analysis,
    AudioClip,
    ChordAlternative,
    ChordEvent,
    ChordLabel,
    Correction,
    FrameProbs,
    Key,
    Pattern,
    Section,
    Song,
)
from engine.server.protocol import (
    ChartMessage,
    ErrorMessage,
    StartMessage,
    StopMessage,
    StoppedMessage,
)
from engine.server.songs import FixChord, OpenedSong, RenameSong, SongListing
from engine.theory.explanations import explained_patterns
from engine.theory.numerals import key_stretch, label_chords

_WHEN = datetime(2026, 1, 1, tzinfo=UTC)

# Fixed, made-up ids rather than the usual default_factory=uuid4: these fixtures are
# regenerated and diffed on every `make check` (see scripts/check_types_gen.py), so a
# fresh random id on every run would make every run look "stale" even with no real
# change to engine/core/types.py.
_SONG_ID = "sample-song-0001"
_ANALYSIS_ID = "sample-analysis-0001"
_ORIGINAL_EVENT_ID = "sample-event-0001"
_PASSING_EVENT_ID = "sample-event-0002"
_CORRECTED_EVENT_ID = "sample-event-0003"
_SIMPLE_EVENT_ID = "sample-event-0004"
_CORRECTION_ID = "sample-correction-0001"


def build_samples() -> dict[str, BaseModel]:
    song = Song(id=_SONG_ID, title="Autumn Leaves", duration_seconds=210.5, created_at=_WHEN)

    clip = AudioClip(sample_rate_hz=22050, source="file", duration_seconds=210.5)

    frame_probs = FrameProbs(
        model_name="btc",
        frame_times=(0.0, 0.5),
        vocabulary=("N", "C:maj"),
        probabilities=((0.1, 0.9), (0.8, 0.2)),
    )

    # What the model rated next best over the Am7: suggestions when fixing it.
    alternative = ChordAlternative(root_pitch_class=0, quality="maj6", probability=0.21)
    original_event = ChordEvent(
        id=_ORIGINAL_EVENT_ID,
        start_time=0.0,
        end_time=2.0,
        root_pitch_class=9,
        quality="min7",
        alternatives=(
            alternative,
            ChordAlternative(root_pitch_class=9, quality="min", probability=0.08),
        ),
    )
    corrected_event = ChordEvent(
        id=_CORRECTED_EVENT_ID,
        start_time=0.0,
        end_time=2.0,
        root_pitch_class=9,
        quality="min7",
        confidence=0.92,
    )
    passing_event = ChordEvent(
        id=_PASSING_EVENT_ID,
        start_time=2.0,
        end_time=2.25,
        root_pitch_class=2,
        quality="7",
        is_passing=True,
    )

    # The Simple view of the two events above: the passing chord folds into the Am7.
    simple_event = ChordEvent(
        id=_SIMPLE_EVENT_ID, start_time=0.0, end_time=2.25, root_pitch_class=9, quality="min7"
    )

    # The whole two-bar sample chart is one section.
    section = Section(label="A", start_time=0.0, end_time=2.25)

    # The Am7 is in A minor; the D7 leads off to G major: two key stretches.
    key = Key(tonic_pitch_class=9, mode="minor")
    stretch = key_stretch(0.0, 2.0, key)
    keys = (stretch, key_stretch(2.0, 2.25, Key(tonic_pitch_class=7, mode="major")))
    # Each chord read in its stretch: Am7 is i7 in A minor, D7 is V7 in G major.
    label = ChordLabel(root_name="A", numeral="i7")

    # The two sample chords make no pattern, so this one is from another song.
    pattern = Pattern(
        name="ii-V-I",
        start_time=8.0,
        end_time=14.0,
        numerals=("ii", "V", "I"),
        repeats=1,
        why_it_works="The B in the G chord sits just a half step below C.",
        listen_for="the B in the G chord rising to C.",
    )

    analysis = Analysis(
        id=_ANALYSIS_ID,
        song_id=song.id,
        model_name="btc",
        chord_events=(original_event, passing_event),
        simple_chord_events=(simple_event,),
        sections=(section,),
        keys=keys,
        chord_labels=label_chords((original_event, passing_event), keys),
        simple_chord_labels=label_chords((simple_event,), keys),
        patterns=explained_patterns((simple_event,), keys),
        created_at=_WHEN,
    )

    correction = Correction(
        id=_CORRECTION_ID,
        analysis_id=analysis.id,
        original=original_event,
        corrected=corrected_event,
        created_at=_WHEN,
        note="model under-reported confidence",
    )

    return {
        "Song": song,
        "AudioClip": clip,
        "FrameProbs": frame_probs,
        "ChordAlternative": alternative,
        "ChordEvent": passing_event,
        "Section": section,
        "Key": key,
        "KeyStretch": stretch,
        "ChordLabel": label,
        "Pattern": pattern,
        "Analysis": analysis,
        "Correction": correction,
        "StartMessage": StartMessage(
            protocol_version=2, clip=AudioClip(sample_rate_hz=22050, source="mic")
        ),
        "StopMessage": StopMessage(),
        # A live chart carries no sections (ADR-0045) and no key (ADR-0057).
        "ChartMessage": ChartMessage(
            analysis=analysis.model_copy(update={"sections": (), "key": None}),
            committed_until=12.0,
        ),
        "StoppedMessage": StoppedMessage(samples=271215, analysis=analysis),
        "ErrorMessage": ErrorMessage(message="'start' arrived twice"),
        "SongListing": SongListing(song=song, source="mic"),
        "OpenedSong": OpenedSong(
            song=song, source="file", analysis=analysis, corrections=(correction,)
        ),
        "RenameSong": RenameSong(title="Autumn Leaves, live"),
        "FixChord": FixChord(start_time=0.0, end_time=2.0, root_pitch_class=0, quality="maj6"),
    }
