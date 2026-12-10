"""Model registry: the one place outside a concrete model's own module that names it.

Code outside `engine/models/` (the eval harness, later the CLI and server) gets a model
by name through `load_model` and only ever sees the `ChordModel` protocol, per CLAUDE.md's
architecture rules. Built in task 1.5 with BTC as the only entry; Chordino joins in 1.6
(ADR-0027, which reverses ADR-0023's deferral).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from engine.models.base import ChordModel
from engine.models.btc import BtcModel

_FACTORIES: Final[dict[str, Callable[[], ChordModel]]] = {
    BtcModel.name: BtcModel,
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
