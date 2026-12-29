"""Tests for the core contract types: construction, validation, and immutability."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from engine.core.types import (
    Analysis,
    AudioClip,
    ChordEvent,
    ChordLabel,
    Correction,
    FrameProbs,
    Key,
    KeyStretch,
    Pattern,
    Section,
    Song,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _chord_event(**overrides: object) -> ChordEvent:
    defaults: dict[str, object] = {
        "start_time": 0.0,
        "end_time": 1.0,
        "root_pitch_class": 0,
        "quality": "maj",
    }
    defaults.update(overrides)
    return ChordEvent(**defaults)  # type: ignore[arg-type]


def test_song_round_trips_through_json() -> None:
    song = Song(title="Test Song", duration_seconds=180.5, created_at=NOW)

    restored = Song.model_validate_json(song.model_dump_json())

    assert restored == song


def test_song_rejects_empty_title() -> None:
    with pytest.raises(ValidationError):
        Song(title="", duration_seconds=10.0, created_at=NOW)


def test_song_rejects_unknown_field() -> None:
    with pytest.raises(ValidationError):
        Song(title="x", duration_seconds=1.0, created_at=NOW, extra_field=1)  # type: ignore[call-arg]


def test_contract_models_are_frozen() -> None:
    song = Song(title="x", duration_seconds=1.0, created_at=NOW)
    with pytest.raises(ValidationError):
        song.title = "y"


def test_audio_clip_defaults_to_mono() -> None:
    clip = AudioClip(sample_rate_hz=22050, source="mic")
    assert clip.channels == 1


@pytest.mark.parametrize("channels", [0, 2])
def test_audio_clip_rejects_non_mono(channels: int) -> None:
    with pytest.raises(ValidationError):
        AudioClip(sample_rate_hz=22050, channels=channels, source="mic")  # type: ignore[arg-type]


def test_chord_event_rejects_end_before_start() -> None:
    with pytest.raises(ValidationError):
        _chord_event(start_time=5.0, end_time=1.0)


def test_chord_event_rejects_out_of_range_pitch_class() -> None:
    with pytest.raises(ValidationError):
        _chord_event(root_pitch_class=12)


def test_chord_event_normalizes_quality_case() -> None:
    event = _chord_event(quality="MAJ7")
    assert event.quality == "maj7"


def test_frame_probs_rejects_mismatched_frame_count() -> None:
    with pytest.raises(ValidationError):
        FrameProbs(
            model_name="btc",
            frame_times=(0.0, 1.0),
            vocabulary=("N", "C:maj"),
            probabilities=((0.5, 0.5),),  # only one row for two frame_times
        )


def test_frame_probs_rejects_mismatched_vocab_width() -> None:
    with pytest.raises(ValidationError):
        FrameProbs(
            model_name="btc",
            frame_times=(0.0,),
            vocabulary=("N", "C:maj"),
            probabilities=((0.5, 0.3, 0.2),),  # three columns, only two vocab entries
        )


def test_frame_probs_accepts_consistent_shape() -> None:
    probs = FrameProbs(
        model_name="btc",
        frame_times=(0.0, 0.1),
        vocabulary=("N", "C:maj"),
        probabilities=((0.9, 0.1), (0.2, 0.8)),
    )
    assert len(probs.probabilities) == len(probs.frame_times)


def test_correction_wraps_original_and_corrected_events() -> None:
    original = _chord_event(quality="maj")
    corrected = _chord_event(quality="min")

    correction = Correction(
        analysis_id="analysis-1",
        original=original,
        corrected=corrected,
        created_at=NOW,
    )

    assert correction.original.quality == "maj"
    assert correction.corrected.quality == "min"


A_MINOR = Key(tonic_pitch_class=9, mode="minor")
SHARPS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def _pattern(start_time: float, end_time: float) -> Pattern:
    return Pattern(
        name="ii-V-I",
        start_time=start_time,
        end_time=end_time,
        numerals=("ii", "V", "I"),
        repeats=1,
        why_it_works="It pulls home.",
        listen_for="the pull.",
    )


def test_pattern_rejects_end_before_start() -> None:
    with pytest.raises(ValidationError, match="end_time must be greater"):
        _pattern(2.0, 1.0)


def test_analysis_carries_both_views_sections_keys_and_patterns_through_json() -> None:
    analysis = Analysis(
        song_id="song-1",
        model_name="btc",
        chord_events=(_chord_event(quality="min7"),),
        simple_chord_events=(_chord_event(quality="min"),),
        sections=(Section(label="A", start_time=0.0, end_time=1.0),),
        keys=(KeyStretch(start_time=0.0, end_time=1.0, key=A_MINOR, root_names=SHARPS),),
        chord_labels=(ChordLabel(root_name="A", numeral="i7"),),
        simple_chord_labels=(ChordLabel(root_name="A", numeral="i"),),
        patterns=(_pattern(0.0, 1.0),),
        created_at=NOW,
    )

    restored = Analysis.model_validate_json(analysis.model_dump_json())

    assert restored == analysis
    assert restored.simple_chord_events[0].quality == "min"
    assert restored.sections[0].label == "A"


@pytest.mark.parametrize("missing", ["simple_chord_events", "sections"])
def test_analysis_requires_its_derived_views(missing: str) -> None:
    fields: dict[str, object] = {
        "song_id": "song-1",
        "model_name": "btc",
        "chord_events": (_chord_event(),),
        "simple_chord_events": (),
        "sections": (),
        "created_at": NOW,
    }
    del fields[missing]
    with pytest.raises(ValidationError, match=missing):
        Analysis(**fields)  # type: ignore[arg-type]


def test_section_rejects_end_before_start() -> None:
    with pytest.raises(ValidationError, match="end_time must be greater"):
        Section(label="A", start_time=2.0, end_time=1.0)


def _analysis_labelled(*labels: ChordLabel) -> Analysis:
    return Analysis(
        song_id="song-1",
        model_name="btc",
        chord_events=(_chord_event(),),
        simple_chord_events=(_chord_event(),),
        sections=(),
        keys=(),
        chord_labels=labels,
        simple_chord_labels=(),
        patterns=(),
        created_at=NOW,
    )


def test_chord_labels_must_be_one_per_chord_or_none() -> None:
    label = ChordLabel(root_name="C", numeral="I")

    assert _analysis_labelled().chord_labels == ()
    assert _analysis_labelled(label).chord_labels == (label,)
    with pytest.raises(ValidationError, match="one per chord"):
        _analysis_labelled(label, label)


def test_a_key_stretch_spells_all_12_pitch_classes() -> None:
    with pytest.raises(ValidationError):
        KeyStretch(start_time=0.0, end_time=1.0, key=A_MINOR, root_names=SHARPS[:11])
