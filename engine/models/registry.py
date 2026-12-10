"""Model registry: the one place outside a concrete model's own module that names it.

Code outside `engine/models/` (the eval harness, later the CLI and server) gets a model
by name through `load_model` and only ever sees the `ChordModel` protocol, per CLAUDE.md's
architecture rules. Built in task 1.5 (ADR-0027, reversing ADR-0023's deferral); Chordino
joined in task 1.6 (ADR-0028).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from engine.models.base import ChordModel
from engine.models.btc import BtcModel
from engine.models.chordino import ChordinoModel

_FACTORIES: Final[dict[str, Callable[[], ChordModel]]] = {
    BtcModel.name: BtcModel,
    ChordinoModel.name: ChordinoModel,
}

MODEL_NAMES: Final[tuple[str, ...]] = tuple(_FACTORIES)


def load_model(name: str) -> ChordModel:
    try:
        factory = _FACTORIES[name]
    except KeyError:
        raise ValueError(
            f"Unknown model {name!r}; known models: {', '.join(MODEL_NAMES)}"
        ) from None
    return factory()
