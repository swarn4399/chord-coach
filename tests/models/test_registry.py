from __future__ import annotations

import pytest

from engine.models.btc import DEFAULT_CHECKPOINT
from engine.models.registry import MODEL_NAMES, load_model


def test_btc_is_registered() -> None:
    assert "btc" in MODEL_NAMES


def test_load_model_rejects_an_unknown_name() -> None:
    with pytest.raises(ValueError, match="Unknown model 'nope'"):
        load_model("nope")


def test_load_model_returns_the_named_model() -> None:
    if not DEFAULT_CHECKPOINT.is_file():
        pytest.skip("BTC checkpoint not present - run `make fetch-btc-assets` first.")
    assert load_model("btc").name == "btc"
