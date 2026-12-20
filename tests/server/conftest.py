"""Every server test saves into a temporary library, never the real `data/` (ADR-0052)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from engine.library.repo import Library
from engine.server.app import app
from engine.server.songs import get_library


@pytest.fixture(autouse=True)
def library(tmp_path: Path) -> Iterator[Library]:
    temporary = Library(tmp_path / "library")
    app.dependency_overrides[get_library] = lambda: temporary
    yield temporary
    app.dependency_overrides.pop(get_library, None)
