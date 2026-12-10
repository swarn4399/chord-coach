#!/usr/bin/env python3
"""Runs the full `make check` sequence and records the result for the progress-log hook.

Why this exists instead of a bare composite `check` target: the Makefile's `check` target
has no recipe of its own, only prerequisites (deliberately, for cmd.exe/sh portability -
see the Makefile's header comment). Make aborts immediately on the first failing
prerequisite, so there is never a point at which a recipe line on `check` itself could run
to record a "fail" result. This script shells out to each step itself instead, so it can
record pass/fail either way, into .cache/last_check.json, then exits with the same status
`make check` would have: 0 only if every step passed.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CACHE_FILE = REPO_ROOT / ".cache" / "last_check.json"

# The individual Makefile targets `check` used to list as prerequisites, in order.
STEPS = [
    "lint",
    "types",
    "boundaries",
    "check-types-gen",
    "test",
    "web-lint",
    "web-types",
    "web-test",
]


def _record(status: str, failed_step: str | None) -> None:
    record = {
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
        "status": status,
        "failed_step": failed_step,
    }
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    for step in STEPS:
        result = subprocess.run(["make", step], cwd=REPO_ROOT, check=False)
        if result.returncode != 0:
            _record(status="fail", failed_step=step)
            print(f"make check failed at step: {step}", file=sys.stderr)
            return result.returncode

    _record(status="pass", failed_step=None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
