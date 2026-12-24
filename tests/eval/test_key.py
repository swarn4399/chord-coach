"""The key eval's annotation reading, scoring, picking and gate (ADR-0057)."""

from __future__ import annotations

from pathlib import Path

import pytest

from engine.core.types import Key, KeyStretch
from engine.theory.key import KRUMHANSL_KESSLER, KeyDetector, NoteSpan
from eval.key import SetScore, pick, regressions, time_score
from eval.key_annotations import (
    AnnotatedSong,
    AnnotatedStretch,
    load_songs,
    parse_key,
    read_chords,
    read_stretches,
)

A_MINOR = Key(tonic_pitch_class=9, mode="minor")
C_MAJOR = Key(tonic_pitch_class=0, mode="major")
E_MAJOR = Key(tonic_pitch_class=4, mode="major")


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _song(*stretches: AnnotatedStretch) -> AnnotatedSong:
    return AnnotatedSong("Artist", "Song", Path("song.lab"), stretches, (), 0.0, 0.0)


def test_stretches_skip_silence_and_no_key_and_join_a_key_across_them() -> None:
    lines = [
        "0.0\t1.0\tSilence",
        "1.0\t5.0\tKey\tE",
        "5.0\t6.0\tKey\tN",
        "6.0\t8.0\tKey\tE",
        "8.0\t9.0\tKey\tG:mixolydian",
    ]

    assert read_stretches(lines) == (
        AnnotatedStretch(1.0, 8.0, "E", E_MAJOR),
        AnnotatedStretch(8.0, 9.0, "G:mixolydian", None),
    )


@pytest.mark.parametrize(
    ("label", "key"),
    [
        ("E", E_MAJOR),
        ("A:minor", A_MINOR),
        ("Cb", Key(tonic_pitch_class=11, mode="major")),
        ("G:mixolydian", None),
        ("C#:modal", None),
    ],
)
def test_a_key_label_is_major_or_minor_or_left_out(label: str, key: Key | None) -> None:
    assert parse_key(label) == key


def test_chords_read_every_harte_spelling_and_count_what_they_skip(tmp_path: Path) -> None:
    lab = _write(tmp_path / "song.lab", "0 2 C:maj\n2 3 N\n3 4 Db\n4 5 D:6\n")

    chords, skipped, total = read_chords(lab)

    assert chords == (
        NoteSpan(0.0, 2.0, frozenset({0, 4, 7})),
        NoteSpan(3.0, 4.0, frozenset({1, 5, 8})),  # Db: a flat root the vocab doesn't know
    )
    assert (skipped, total) == (1.0, 4.0)  # D:6 isn't valid Harte; N isn't a chord


def test_songs_pair_keys_with_chords_by_file_name_and_count_key_changes(tmp_path: Path) -> None:
    keys, chords = tmp_path / "keylab", tmp_path / "chordlab"
    _write(keys / "Carole King" / "Tapestry" / "01 Song.lab", "0 4 Key A:minor\n4 5 Key C\n")
    _write(chords / "Carole King" / "01 Song.lab", "0 5 A:min\n")

    [song] = load_songs(keys)

    assert (song.artist, song.name, song.changes) == ("Carole King", "01 Song", 1)
    assert [stretch.key for stretch in song.stretches] == [A_MINOR, C_MAJOR]


def test_the_time_score_weighs_each_key_by_how_long_it_overlaps() -> None:
    song = _song(AnnotatedStretch(0.0, 10.0, "A:minor", A_MINOR))
    found = (
        KeyStretch(start_time=0.0, end_time=5.0, key=A_MINOR),
        KeyStretch(start_time=5.0, end_time=10.0, key=C_MAJOR),  # the relative key: 0.3
    )

    weighted, exact, scored = time_score(song, found)

    assert weighted == pytest.approx(0.65)
    assert (exact, scored) == (0.5, 10.0)


def test_time_in_a_mode_is_not_scored_and_uncovered_time_scores_0() -> None:
    song = _song(
        AnnotatedStretch(0.0, 4.0, "E", E_MAJOR),
        AnnotatedStretch(4.0, 8.0, "G:mixolydian", None),
    )
    found = (KeyStretch(start_time=2.0, end_time=8.0, key=E_MAJOR),)

    assert time_score(song, found) == (0.5, 0.5, 4.0)


def test_the_pick_is_the_best_score_within_the_change_limit() -> None:
    flickering = KeyDetector(KRUMHANSL_KESSLER, window=8.0, change_penalty=1.0)
    steady = KeyDetector(KRUMHANSL_KESSLER, window=30.0, change_penalty=4.0)
    results = {
        flickering: SetScore(score=0.9, exact=0.9, changes=40, annotated_changes=20),
        steady: SetScore(score=0.8, exact=0.8, changes=30, annotated_changes=20),
    }

    assert pick(results) == steady


def test_the_gate_names_each_part_that_dropped_past_the_tolerance() -> None:
    baseline = {"beatles": 0.8, "chain": 0.9}

    assert regressions({"beatles": 0.796, "chain": 0.8}, baseline, 0.005) == ["chain"]
