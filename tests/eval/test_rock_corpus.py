"""Reading the Rock Corpus's harmonic analyses as timed chords (ADR-0064)."""

from __future__ import annotations

from pathlib import Path

import pytest

from eval.rock_corpus import RockChord, load_analyses, read_analysis, read_bar_times

TWO_SECOND_BARS = [0.0, 2.0, 4.0, 6.0, 8.0]


def _read(har: str) -> list[tuple[str, int, float, float]]:
    """(degree as written, tonic, start, end) of each chord."""
    return [
        (c.step, c.tonic, c.event.start_time, c.event.end_time)
        for c in read_analysis(har, TWO_SECOND_BARS)
    ]


def _chord(numeral: str) -> RockChord:
    [chord] = read_analysis(f"S: [C] {numeral} |", TWO_SECOND_BARS)
    return chord


def test_rules_expand_and_repeat_into_bars() -> None:
    har = """% A song
    BP: I | IV |   % a comment
    S: [D] $BP*2
    """
    assert _read(har) == [("I", 2, 0, 2), ("IV", 2, 2, 4), ("I", 2, 4, 6), ("IV", 2, 6, 8)]


def test_a_bars_numerals_share_it_and_a_dot_repeats_the_last() -> None:
    assert _read("S: [C] I . . V |") == [("I", 0, 0, 1.5), ("V", 0, 1.5, 2)]


def test_empty_bars_hold_the_last_chord() -> None:
    assert _read("S: [C] I | | IV |*2") == [("I", 0, 0, 4), ("IV", 0, 4, 8)]


def test_a_key_change_starts_a_new_chord_and_meters_are_skipped() -> None:
    assert _read("S: [C] [12/8] I | [Eb] I |") == [("I", 0, 0, 2), ("I", 3, 2, 4)]


def test_rests_are_left_out() -> None:
    assert _read("S: [C] R | I |") == [("I", 0, 2, 4)]


def test_past_the_last_barline_bars_keep_their_pace() -> None:
    [chord] = read_analysis("S: [C] I |*3", [0.0, 2.0])
    assert chord.event.end_time == 6


@pytest.mark.parametrize(
    ("numeral", "root", "quality"),
    [
        ("I", 0, "maj"),
        ("vi", 9, "min"),
        ("bVII", 10, "maj"),
        ("#ivo", 6, "dim"),
        ("V7", 7, "7"),
        ("IV7", 5, "maj7"),
        ("Id7", 0, "7"),
        ("ii65", 2, "min7"),
        ("iih7", 2, "hdim7"),
        ("viix7", 11, "dim7"),
        ("Va", 7, "aug"),
        ("Vs4", 7, "sus4"),
        ("IV64", 5, "maj"),
    ],
)
def test_numerals_become_chords_in_the_key(numeral: str, root: int, quality: str) -> None:
    chord = _chord(numeral)

    assert (chord.event.root_pitch_class, chord.event.quality) == (root, quality)
    assert not chord.is_applied


def test_an_applied_chord_is_counted_from_its_target() -> None:
    chord = _chord("V7/ii")

    assert (chord.event.root_pitch_class, chord.event.quality) == (9, "7")
    assert chord.is_applied


def test_an_unknown_numeral_is_an_error() -> None:
    with pytest.raises(ValueError, match="not a Roman numeral"):
        _chord("H")


def test_bar_times_are_the_first_column() -> None:
    assert read_bar_times("1.5\t0\n3.25\t1\n") == [1.5, 3.25]


def test_a_song_is_loaded_with_both_authors_and_skipped_without_chords(tmp_path: Path) -> None:
    (tmp_path / "imagine.tim").write_text("0\t0\n2\t1\n", encoding="latin-1")
    (tmp_path / "imagine_dt.har").write_text("S: [C] I |", encoding="latin-1")
    (tmp_path / "imagine_tdc.har").write_text("S: [C] IV |", encoding="latin-1")
    (tmp_path / "bring_the_noise.tim").write_text("0\t0\n2\t1\n", encoding="latin-1")

    songs = load_analyses(tmp_path)

    assert list(songs) == ["imagine"]
    assert [songs["imagine"][author][0].step for author in ("dt", "tdc")] == ["I", "IV"]
