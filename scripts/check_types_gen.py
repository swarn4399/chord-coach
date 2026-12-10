#!/usr/bin/env python3
"""Fails if web/src/api/generated-types.ts is stale relative to engine/core/types.py.

Regenerates into a temp file (never touches the committed output) and diffs it against
what's committed. `make check` runs this so a contract change without a `make gen-types`
run fails loudly instead of silently shipping an out-of-date TS type.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from gen_types import (
    DEFAULT_FIXTURES_OUTPUT,
    DEFAULT_OUTPUT,
    REPO_ROOT,
    generate_fixtures,
    generate_ts,
)

# (committed path, temp filename, regenerator)
_TARGETS = [
    (DEFAULT_OUTPUT, "generated-types.ts", generate_ts),
    (DEFAULT_FIXTURES_OUTPUT, "generated-fixtures.ts", generate_fixtures),
]


def main() -> int:
    stale: list[Path] = []

    with tempfile.TemporaryDirectory() as tmp:
        for committed_path, tmp_name, regenerate in _TARGETS:
            if not committed_path.exists():
                print(
                    f"{committed_path} does not exist - run `make gen-types` first.",
                    file=sys.stderr,
                )
                return 1

            fresh_path = Path(tmp) / tmp_name
            regenerate(fresh_path)
            if fresh_path.read_text(encoding="utf-8") != committed_path.read_text(encoding="utf-8"):
                stale.append(committed_path)

    if stale:
        names = ", ".join(p.relative_to(REPO_ROOT).as_posix() for p in stale)
        print(
            f"Out of date with engine/core/types.py: {names}.\n"
            "Run `make gen-types` and commit the result.",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
