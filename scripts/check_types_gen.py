#!/usr/bin/env python3
"""Fails if web/src/api/'s generated files are stale relative to the engine.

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
    DEFAULT_VOCAB_OUTPUT,
    REPO_ROOT,
    generate_fixtures,
    generate_ts,
    generate_vocab,
)

# (committed path, temp filename, regenerator)
_TARGETS = [
    (DEFAULT_OUTPUT, "generated-types.ts", generate_ts),
    (DEFAULT_FIXTURES_OUTPUT, "generated-fixtures.ts", generate_fixtures),
    (DEFAULT_VOCAB_OUTPUT, "generated-vocab.ts", generate_vocab),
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
            f"Out of date with the engine: {names}.\nRun `make gen-types` and commit the result.",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
