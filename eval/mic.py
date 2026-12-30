"""`make eval-mic`: how much accuracy a mic recording loses against the file (ADR-0048).

For each eval song with a recording at eval/data/mic/<song id>.wav (the page's WAV of
the song played through a speaker, saved with ⋮ → Download), the recording is lined up
with the file in eval/data/audio/ (`eval.align`), both are charted as the app charts them
(a recording's tone is corrected, ADR-0063), and both charts are scored over exactly the
span the recording covers.

It only reports: recordings depend on the room, speaker and mic, so there is no
baseline to gate on. It fails only if a recording can't be lined up.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

import librosa
import mir_eval

from engine.models.base import ChordModel
from engine.models.registry import load_model
from engine.pipeline import analyze, analyze_samples
from eval.align import AlignmentError, find_offset
from eval.harness import METRICS, Scores, crop, score_intervals, to_labeled_intervals, weighted_mean
from eval.songs import AUDIO_DIR, MIC_DIR, SONGS, EvalSong

SAMPLE_RATE_HZ: Final = 22050


def main() -> int:
    recorded = [(song, path) for song in SONGS if (path := song.find_mic_recording())]
    if not recorded:
        print(f"No recordings in {MIC_DIR} (<song id>.wav, see eval/songs.py).", file=sys.stderr)
        return 1
    missing = [song.id for song, _ in recorded if song.find_audio() is None]
    if missing:
        print(f"Missing the file version in {AUDIO_DIR}: {', '.join(missing)}", file=sys.stderr)
        return 1

    model = load_model("btc")
    print(
        f"{'song':<36} {'offset':>8} {'clarity':>7} {'halves':>7} {'span':>6}"
        f" {'file':>6} {'mic':>6} {'drop':>6}  (majmin)"
    )
    compared: list[tuple[float, Scores, Scores]] = []
    for song, recording in recorded:
        result = _compare(song, recording, model)
        if result is not None:
            compared.append(result)
    if compared:
        _print_totals(compared)
    return 0 if len(compared) == len(recorded) else 1


def _compare(
    song: EvalSong, recording: Path, model: ChordModel
) -> tuple[float, Scores, Scores] | None:
    """The span both were scored over, and the file's and the mic's scores on it."""
    audio = song.find_audio()
    assert audio is not None  # checked in main()
    mic_samples, _ = librosa.load(recording, sr=SAMPLE_RATE_HZ, mono=True)
    file_samples, _ = librosa.load(audio, sr=SAMPLE_RATE_HZ, mono=True)
    try:
        alignment = find_offset(mic_samples, file_samples, SAMPLE_RATE_HZ)
    except AlignmentError as error:
        print(f"{song.id:<36} not scored: {error}")
        return None

    ref_intervals, ref_labels = mir_eval.io.load_labeled_intervals(str(song.annotation_path))
    start = max(alignment.offset, float(ref_intervals[0, 0]))
    end = min(alignment.offset + len(mic_samples) / SAMPLE_RATE_HZ, float(ref_intervals[-1, 1]))
    reference = crop(ref_intervals, ref_labels, start, end)
    file_intervals, file_labels = to_labeled_intervals(analyze(audio, model).events)
    mic_chart = analyze_samples(mic_samples, SAMPLE_RATE_HZ, model)
    mic_intervals, mic_labels = to_labeled_intervals(mic_chart.events)
    file_scores = score_intervals(*crop(file_intervals, file_labels, start, end), *reference)
    mic_scores = score_intervals(
        *crop(mic_intervals + alignment.offset, mic_labels, start, end), *reference
    )

    file_majmin, mic_majmin = file_scores["majmin"], mic_scores["majmin"]
    print(
        f"{song.id:<36} {alignment.offset:>7.3f}s {alignment.clarity:>7.1f}"
        f" {alignment.halves_difference * 1000:>5.1f}ms {end - start:>5.0f}s"
        f" {file_majmin:>6.3f} {mic_majmin:>6.3f} {file_majmin - mic_majmin:>6.3f}"
    )
    return end - start, file_scores, mic_scores


def _print_totals(compared: list[tuple[float, Scores, Scores]]) -> None:
    file_total = weighted_mean([(span, scores) for span, scores, _ in compared])
    mic_total = weighted_mean([(span, scores) for span, _, scores in compared])
    print(f"\nWeighted by span, {len(compared)} songs:")
    print(f"{'metric':<10} {'file':>6} {'mic':>6} {'drop':>6}")
    for metric in METRICS:
        drop = file_total[metric] - mic_total[metric]
        print(f"{metric:<10} {file_total[metric]:>6.3f} {mic_total[metric]:>6.3f} {drop:>6.3f}")


if __name__ == "__main__":
    raise SystemExit(main())
