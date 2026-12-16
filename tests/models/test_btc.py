"""Task 1.2's gate: BtcModel on a synthetic C-major/A-minor tone file -> correct roots.

This necessarily runs real inference through a pretrained transformer checkpoint, so
it's slower than a typical unit test (a few seconds, not milliseconds) - there's no
way to check what BtcModel.predict() actually returns without running the model.
"""

from __future__ import annotations

import collections
import warnings
import wave
from pathlib import Path

import numpy as np
import pytest

from engine.models.btc import DEFAULT_CHECKPOINT, BtcModel

SAMPLE_RATE_HZ = 22050
SECONDS_PER_CHORD = 12.0


def _sine(freq_hz: float, duration_s: float, sample_rate_hz: int) -> np.ndarray:
    t = np.arange(int(duration_s * sample_rate_hz)) / sample_rate_hz
    return np.sin(2 * np.pi * freq_hz * t)


def _chord_tone(
    bass_hz: float, triad_hz: tuple[float, float, float], duration_s: float
) -> np.ndarray:
    """A sustained chord: a loud bass note plus a quieter triad above it.

    Real recordings imply a chord's root mainly through the bass register - a bare,
    bass-less triad is more ambiguous (e.g. plain C-E-G is also "the upper notes of an
    Am7"), so the bass note here is what makes "root" a well-defined thing to assert
    on at all.
    """
    bass = 0.6 * _sine(bass_hz, duration_s, SAMPLE_RATE_HZ)
    triad = sum(0.15 * _sine(f, duration_s, SAMPLE_RATE_HZ) for f in triad_hz)
    return bass + triad


def _write_wav(path: Path, samples: np.ndarray) -> None:
    clipped = np.clip(samples, -1.0, 1.0)
    pcm16 = (clipped * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(SAMPLE_RATE_HZ)
        wav_file.writeframes(pcm16.tobytes())


@pytest.fixture(scope="module")
def btc_model() -> BtcModel:
    if not DEFAULT_CHECKPOINT.is_file():
        pytest.skip("BTC checkpoint not present - run `make fetch-btc-assets` first.")
    return BtcModel()


@pytest.fixture(scope="module")
def c_major_a_minor_wav(tmp_path_factory: pytest.TempPathFactory) -> Path:
    c_major = _chord_tone(
        bass_hz=130.81, triad_hz=(261.63, 329.63, 392.00), duration_s=SECONDS_PER_CHORD
    )
    a_minor = _chord_tone(
        bass_hz=110.00, triad_hz=(220.00, 261.63, 329.63), duration_s=SECONDS_PER_CHORD
    )
    samples = np.concatenate([c_major, a_minor])

    path = tmp_path_factory.mktemp("btc-test") / "c_major_a_minor.wav"
    _write_wav(path, samples)
    return path


def _dominant_root(labels: list[str]) -> str:
    """The chord-root letter (before any ':quality'), by majority vote across frames.

    A plain sine-wave chord lacks the timbre of real instruments, so a few frames
    reasonably come back as "N"/"X" (no chord / unclassifiable) or a passing
    misread - majority vote is what "correct roots" can mean here, not every frame.
    """
    roots = [label.split(":")[0] for label in labels if label not in ("N", "X")]
    return collections.Counter(roots).most_common(1)[0][0]


def test_btc_model_predicts_correct_roots(btc_model: BtcModel, c_major_a_minor_wav: Path) -> None:
    frame_probs = btc_model.predict(c_major_a_minor_wav)

    assert frame_probs.model_name == "btc"
    assert len(frame_probs.vocabulary) == 170
    assert len(frame_probs.probabilities) == len(frame_probs.frame_times)

    best_label_per_frame = [
        frame_probs.vocabulary[int(np.argmax(row))] for row in frame_probs.probabilities
    ]

    midpoint = len(best_label_per_frame) // 2
    c_major_labels = best_label_per_frame[:midpoint]
    a_minor_labels = best_label_per_frame[midpoint:]

    assert _dominant_root(c_major_labels) == "C"
    assert _dominant_root(a_minor_labels) == "A"


def test_predict_does_not_warn_about_the_short_final_chunk(
    btc_model: BtcModel, tmp_path: Path
) -> None:
    # BTC analyses 10 s chunks; 300 samples past 10 s leaves a final chunk too short
    # for librosa's lowest-octave FFT, which upstream lets warn on nearly every song.
    samples = 0.3 * _sine(220.0, 10.0 + 300 / SAMPLE_RATE_HZ, SAMPLE_RATE_HZ)
    path = tmp_path / "ten_seconds_and_a_bit.wav"
    _write_wav(path, samples)

    with warnings.catch_warnings():
        warnings.filterwarnings("error", message="n_fft=.* is too large")
        btc_model.predict(path)


def test_predict_handles_audio_shorter_than_one_chunk(btc_model: BtcModel, tmp_path: Path) -> None:
    # Upstream only assigns its features inside the full-10 s-chunk loop, so audio of
    # 10 s or less crashed; a live recording's first pass is 5 s of audio.
    path = tmp_path / "five_seconds.wav"
    _write_wav(path, _chord_tone(130.81, (261.63, 329.63, 392.00), 5.0))

    frame_probs = btc_model.predict(path)

    assert 4.5 < frame_probs.frame_times[-1] < 5.0
