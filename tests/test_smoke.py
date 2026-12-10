"""Smoke test: the package imports and reports a version."""

import engine


def test_version_is_exposed() -> None:
    assert engine.__version__ == "0.1.0"
