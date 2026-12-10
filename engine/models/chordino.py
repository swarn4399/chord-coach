"""`ChordinoModel`: the Chordino Vamp plugin behind the `ChordModel` protocol (ADR-0028).

Chordino (Mauch's NNLS Chroma) is a classical chroma + HMM chord estimator, used as the
comparison baseline for BTC (ADR-0009). It's a C++ Vamp plugin, so it runs out of
process: Sonic Annotator (fetched by `make fetch-chordino`) hosts it and writes the
chord changes as CSV. The plugin itself, `nnls-chroma.dll`, comes from the Vamp Plugin
Pack installer, which puts it on Vamp's default plugin path.

Chordino outputs labelled change points, not probabilities. Each change point becomes
one `FrameProbs` frame with all probability on its label, so frames are not evenly
spaced and every event's confidence is 1.0.
"""

from __future__ import annotations

import csv
import io
import subprocess
from pathlib import Path

from engine.core.types import FrameProbs

SONIC_ANNOTATOR = (
    Path(__file__).resolve().parents[2] / "vendor" / "sonic-annotator" / "sonic-annotator.exe"
)
# Chordino's default transform with Harte-syntax labels switched on ("A:min7", "C/5").
TRANSFORM = Path(__file__).resolve().parent / "chordino_simplechord.n3"


class ChordinoModel:
    name = "chordino"

    def __init__(self, sonic_annotator: Path = SONIC_ANNOTATOR) -> None:
        if not sonic_annotator.is_file():
            raise FileNotFoundError(
                f"Sonic Annotator not found at {sonic_annotator}. Run `make fetch-chordino` "
                "and install the Vamp Plugin Pack (for nnls-chroma.dll) first."
            )
        self._sonic_annotator = sonic_annotator

    def predict(self, audio_path: Path) -> FrameProbs:
        result = subprocess.run(
            [
                str(self._sonic_annotator),
                "-t",
                str(TRANSFORM),
                "-w",
                "csv",
                "--csv-stdout",
                str(audio_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0 or not result.stdout:
            raise RuntimeError(f"Chordino failed on {audio_path}:\n{result.stderr}")
        return frame_probs_from_csv(result.stdout, model_name=self.name)


def frame_probs_from_csv(csv_text: str, *, model_name: str) -> FrameProbs:
    """Sonic Annotator's CSV rows (`file, time, "label"`) as one-hot `FrameProbs`."""
    changes = [(float(row[1]), row[2]) for row in csv.reader(io.StringIO(csv_text)) if row]
    vocabulary = tuple(sorted({label for _, label in changes}))
    return FrameProbs(
        model_name=model_name,
        frame_times=tuple(time for time, _ in changes),
        vocabulary=vocabulary,
        probabilities=tuple(
            tuple(1.0 if entry == label else 0.0 for entry in vocabulary) for _, label in changes
        ),
    )
