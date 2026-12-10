"""`BtcModel`: the vendored BTC-ISMIR19 transformer behind the `ChordModel` protocol.

The vendored code at vendor/btc/ isn't a Python package - it's a standalone script
tree whose internal modules import each other as top-level names (`from utils.hparams
import HParams`, not `from vendor.btc.utils.hparams import HParams`), because it was
written to be run with its own directory as the working directory and on `sys.path`.
Rather than rewrite those internal imports (a much larger patch footprint than the
compatibility fixes in vendor/btc/VENDORED.md), this module puts vendor/btc/ on
`sys.path` once and imports the vendored names from there. This is a real, if
well-contained, side effect: after the first `BtcModel` is constructed, any later
`import utils` anywhere in this process resolves to the vendored package. Nothing
else in this codebase has a top-level module named `utils`, so this is a deliberate,
documented tradeoff, not an overlooked risk - see ADR-0023.
"""

from __future__ import annotations

import sys
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import numpy as np
import torch
import torch.nn.functional as F

from engine.core.types import FrameProbs

VENDOR_BTC_DIR = Path(__file__).resolve().parents[2] / "vendor" / "btc"
DEFAULT_CHECKPOINT = VENDOR_BTC_DIR / "assets" / "btc_model_large_voca.pt"
LARGE_VOCAB_SIZE = 170

# torch.nn.Module.__getattr__ is typed to return `Tensor | Module` for any dynamic
# attribute (how submodules and parameters are both commonly accessed), which isn't
# directly callable to mypy. These two submodules are cast once, here, to their real
# shape (with probs_out=True baked in - see __init__) rather than inline at every
# call site in predict().
_SelfAttnLayers = Callable[[torch.Tensor], tuple[torch.Tensor, list[Any]]]
_OutputLayer = Callable[[torch.Tensor], torch.Tensor]


def _ensure_vendor_on_path() -> None:
    path_str = str(VENDOR_BTC_DIR)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)


class BtcModel:
    """Large-vocabulary (170-class) chord recognition via the vendored BTC model."""

    name = "btc"

    def __init__(self, checkpoint_path: Path = DEFAULT_CHECKPOINT) -> None:
        if not checkpoint_path.is_file():
            raise FileNotFoundError(
                f"BTC checkpoint not found at {checkpoint_path}. Run `make fetch-btc-assets` first."
            )

        _ensure_vendor_on_path()
        from btc_model import BTC_model as _BTC_model  # vendored; see VENDORED.md
        from utils.hparams import HParams as _HParams
        from utils.mir_eval_modules import idx2voca_chord

        config = _HParams.load(str(VENDOR_BTC_DIR / "run_config.yaml"))
        config.feature["large_voca"] = True
        config.model["num_chords"] = LARGE_VOCAB_SIZE
        # Raw per-class logits instead of just the top-2 predicted indices - see
        # utils/transformer_modules.py's SoftmaxOutputLayer. We need the full
        # distribution for FrameProbs; test.py (upstream's own demo) only ever needs
        # the single best label, so it leaves this False.
        config.model["probs_out"] = True

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        model = _BTC_model(config=config.model).to(device)
        checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
        model.load_state_dict(checkpoint["model"])
        model.eval()

        idx_to_chord = idx2voca_chord()
        vocabulary = tuple(idx_to_chord[i] for i in range(LARGE_VOCAB_SIZE))

        self._config = config
        self._device = device
        # Typed as the generic base class, not the vendored BTC_model: that class
        # lives outside any importable package (see this module's docstring), so
        # there's no static type for mypy to check it against. See ADR-0023.
        self._model: torch.nn.Module = model
        self._self_attn_layers = cast(_SelfAttnLayers, model.self_attn_layers)
        self._output_layer = cast(_OutputLayer, model.output_layer)
        self._mean = checkpoint["mean"]
        self._std = checkpoint["std"]
        self._vocabulary = vocabulary

    def predict(self, audio_path: Path) -> FrameProbs:
        _ensure_vendor_on_path()
        from utils.mir_eval_modules import audio_file_to_features

        with warnings.catch_warnings():
            # BTC analyses 10 s chunks, and the leftover final chunk is usually shorter
            # than librosa's lowest-octave FFT window, so librosa zero-pads it and warns
            # on nearly every song. It affects at most the last frame, often silence.
            warnings.filterwarnings(
                "ignore", message=r"n_fft=\d+ is too large", category=UserWarning
            )
            feature, feature_per_second, _song_length_seconds = audio_file_to_features(
                str(audio_path), self._config
            )
        feature = feature.T
        feature = (feature - self._mean) / self._std
        n_timestep = self._config.model["timestep"]

        num_real_frames = feature.shape[0]
        num_pad = n_timestep - (num_real_frames % n_timestep)
        feature = np.pad(feature, ((0, num_pad), (0, 0)), mode="constant", constant_values=0)
        num_instances = feature.shape[0] // n_timestep

        frame_times: list[float] = []
        probability_rows: list[tuple[float, ...]] = []

        with torch.no_grad():
            feature_tensor = (
                torch.tensor(feature, dtype=torch.float32).unsqueeze(0).to(self._device)
            )
            for t in range(num_instances):
                window = feature_tensor[:, n_timestep * t : n_timestep * (t + 1), :]
                self_attn_output, _weights = self._self_attn_layers(window)
                # probs_out=True (set in __init__) makes this return a single logits
                # tensor, not the (prediction, second) tuple test.py unpacks - see
                # SoftmaxOutputLayer.forward in utils/transformer_modules.py.
                logits = self._output_layer(self_attn_output)
                probs = F.softmax(logits, dim=-1).squeeze(0)

                for i in range(n_timestep):
                    frame_index = n_timestep * t + i
                    if frame_index >= num_real_frames:
                        break  # don't report the zero-padded tail frames
                    frame_times.append(feature_per_second * frame_index)
                    probability_rows.append(tuple(probs[i].tolist()))

        return FrameProbs(
            model_name=self.name,
            frame_times=tuple(frame_times),
            vocabulary=self._vocabulary,
            probabilities=tuple(probability_rows),
        )
