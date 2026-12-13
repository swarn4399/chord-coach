#!/usr/bin/env python3
"""Stop hook: reminds Claude to add an ADR when a contract file changed without one.

Deterministic git-diff check, no LLM involved. If this invocation's working tree has an
uncommitted change to a "contract file" (per CLAUDE.md's Contract rules) and no file under
docs/decisions/ also changed, blocks the stop once asking for an ADR, or a reason why none
is needed. Respects stop_hook_active so it never blocks twice in a row for the same stop
attempt - see "Stop decision control" in the Claude Code hooks reference.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

# Overridable so tests can point this at a throwaway git repo instead of mutating the
# real one. In production (invoked as a Claude Code hook) the env var is unset and this
# falls back to this script's own location.
# `or` on the string, not the Path: Path("") is "." and always truthy, which silently
# made the cwd the repo root whenever the variable was unset.
REPO_ROOT = Path(os.environ.get("CHORD_COACH_REPO_ROOT") or Path(__file__).resolve().parents[2])

# Mirrors CLAUDE.md's "Contract rules": changes here need an ADR + user approval.
CONTRACT_FILES = frozenset(
    {
        "engine/core/types.py",
        "engine/server/protocol.py",
        "engine/library/schema.sql",
        "pyproject.toml",
        "web/package.json",
        "CLAUDE.md",
    }
)

ADR_DIR_PREFIX = "docs/decisions/"

REMINDER = "Contract/dependency changed. Add or update an ADR, or reply why none is needed."


def _changed_paths() -> list[str]:
    """Every file with an uncommitted change: staged, unstaged, or untracked."""
    result = subprocess.run(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    paths = []
    for line in result.stdout.splitlines():
        if not line:
            continue
        # Porcelain v1: two status chars, a space, then the path (renames use " -> ").
        path = line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.append(path)
    return paths


def main() -> int:
    try:
        payload: dict[str, object] = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0

    if payload.get("stop_hook_active"):
        return 0

    changed = _changed_paths()
    contract_changed = any(path in CONTRACT_FILES for path in changed)
    adr_changed = any(path.startswith(ADR_DIR_PREFIX) for path in changed)

    if contract_changed and not adr_changed:
        print(json.dumps({"decision": "block", "reason": REMINDER}))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
