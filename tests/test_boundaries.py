"""`make boundaries` must not fail for reasons unrelated to the layer rules.

On Windows, import-linter's progress spinner crashed with a UnicodeEncodeError when its
output went to a cp1252 console, so the step failed at random without checking anything.
The null device counts as a console on Windows, which makes the crash happen every time.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_boundaries_passes_with_output_to_the_null_device() -> None:
    result = subprocess.run(
        ["make", "boundaries"],
        cwd=REPO_ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr[-2000:]
