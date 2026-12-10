from __future__ import annotations

from eval.songs import EVAL_DIR, baseline_path


def test_btc_keeps_the_original_baseline_file_and_others_get_their_own() -> None:
    assert baseline_path("btc") == EVAL_DIR / "baseline.json"
    assert baseline_path("chordino") == EVAL_DIR / "baseline-chordino.json"
