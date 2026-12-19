"""The eval set: 10 Isophonics Beatles songs (ADR-0027).

The annotations are fetched by `make fetch-eval-annotations`. The audio is the user's
own copy of each track, placed at `eval/data/audio/<song id>.<ext>`. It is git-ignored
like all audio (CLAUDE.md), as are the mic recordings `make eval-mic` compares it with,
at `eval/data/mic/<song id>.wav` (ADR-0048). The annotations were made against the 1987
CD pressings, so other masterings can shift the timing a little.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

EVAL_DIR: Final = Path(__file__).resolve().parent
DATA_DIR: Final = EVAL_DIR / "data"
AUDIO_DIR: Final = DATA_DIR / "audio"
ANNOTATIONS_DIR: Final = DATA_DIR / "isophonics"
MIC_DIR: Final = DATA_DIR / "mic"


def baseline_path(model: str) -> Path:
    """BTC's baseline is eval/baseline.json; every other model gets its own file."""
    return EVAL_DIR / ("baseline.json" if model == "btc" else f"baseline-{model}.json")


AUDIO_EXTENSIONS: Final = (".flac", ".wav", ".mp3", ".m4a")


@dataclass(frozen=True)
class EvalSong:
    id: str
    lab_path: str  # path of the chord .lab inside the Isophonics archive

    @property
    def annotation_path(self) -> Path:
        return ANNOTATIONS_DIR / self.lab_path

    def find_audio(self) -> Path | None:
        for extension in AUDIO_EXTENSIONS:
            candidate = AUDIO_DIR / f"{self.id}{extension}"
            if candidate.is_file():
                return candidate
        return None

    def find_mic_recording(self) -> Path | None:
        """The page's WAV of this song played through a speaker, saved with ⋮ → Download."""
        candidate = MIC_DIR / f"{self.id}.wav"
        return candidate if candidate.is_file() else None


_BEATLES: Final = "chordlab/The Beatles"

SONGS: Final[tuple[EvalSong, ...]] = (
    EvalSong(
        "i_saw_her_standing_there",
        f"{_BEATLES}/01_-_Please_Please_Me/01_-_I_Saw_Her_Standing_There.lab",
    ),
    EvalSong(
        "a_hard_days_night",
        f"{_BEATLES}/03_-_A_Hard_Day's_Night/01_-_A_Hard_Day's_Night.lab",
    ),
    EvalSong("help", f"{_BEATLES}/05_-_Help!/01_-_Help!.lab"),
    EvalSong("yesterday", f"{_BEATLES}/05_-_Help!/13_-_Yesterday.lab"),
    EvalSong("michelle", f"{_BEATLES}/06_-_Rubber_Soul/07_-_Michelle.lab"),
    EvalSong("in_my_life", f"{_BEATLES}/06_-_Rubber_Soul/11_-_In_My_Life.lab"),
    EvalSong(
        "here_there_and_everywhere",
        f"{_BEATLES}/07_-_Revolver/05_-_Here,_There_And_Everywhere.lab",
    ),
    EvalSong(
        "with_a_little_help_from_my_friends",
        f"{_BEATLES}/08_-_Sgt._Pepper's_Lonely_Hearts_Club_Band/"
        "02_-_With_A_Little_Help_From_My_Friends.lab",
    ),
    EvalSong("something", f"{_BEATLES}/11_-_Abbey_Road/02_-_Something.lab"),
    EvalSong("let_it_be", f"{_BEATLES}/12_-_Let_It_Be/06_-_Let_It_Be.lab"),
)
