#!/usr/bin/env python3
"""Stop hook: maintains the daily progress log at docs/progress/YYYY-MM-DD.md.

Two jobs, both run every time Claude finishes responding (the Stop event fires once per
turn, not once per session):

1. Append a deterministic "Auto" entry: a timestamp, commits made since the last Auto
   entry, the working tree's currently-changed files, and the last `make check` result
   from .cache/last_check.json (written by scripts/record_check.py). No LLM involved -
   plain git and filesystem reads. This is "Hook A" in docs/decisions (§3 of the roadmap).

2. If today's file has an Auto entry but no "## Summary (session <id>)" heading for this
   session yet, block the stop once so Claude writes one: 3-5 lines on what was done,
   what was learned, what's next, and blockers. This is "Hook B", folded into the same
   script rather than a second process so hook A's append always happens before hook B's
   check runs against it. Respects stop_hook_active so it never traps the session.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

# Overridable so tests can point this at a throwaway git repo instead of mutating the
# real one. In production (invoked as a Claude Code hook) the env var is unset and this
# falls back to this script's own location.
# `or` on the string, not the Path: Path("") is "." and always truthy, which silently
# made the cwd the repo root whenever the variable was unset.
REPO_ROOT = Path(os.environ.get("CHORD_COACH_REPO_ROOT") or Path(__file__).resolve().parents[2])
PROGRESS_DIR = REPO_ROOT / "docs" / "progress"
CACHE_FILE = REPO_ROOT / ".cache" / "last_check.json"

LAST_COMMIT_RE = re.compile(r"<!-- last-logged-commit: ([0-9a-f]*) -->")

# The log's own bookkeeping writes are never interesting "activity" to report on.
_IGNORED_CHANGED_PREFIX = "docs/progress/"


def _run_git(args: list[str]) -> str:
    result = subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    # Only trailing whitespace is safe to drop: `git status --porcelain` lines can
    # legitimately start with a space (it's a status-column placeholder), and a plain
    # .strip() would eat that leading space off the first line, corrupting the fixed-
    # column parsing in _changed_files() for exactly one entry.
    return result.stdout.rstrip()


def _current_head() -> str:
    return _run_git(["rev-parse", "HEAD"])


def _commits_since(last_commit: str) -> list[str]:
    if not last_commit:
        return []
    output = _run_git(["log", f"{last_commit}..HEAD", "--oneline"])
    return [line for line in output.splitlines() if line]


def _changed_files() -> list[str]:
    output = _run_git(["status", "--porcelain=v1", "--untracked-files=all"])
    paths = [line[3:] for line in output.splitlines() if line]
    return [p for p in paths if not p.startswith(_IGNORED_CHANGED_PREFIX)]


def _last_check_summary() -> str:
    if not CACHE_FILE.exists():
        return "(not run yet)"
    try:
        data: dict[str, Any] = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return "(unreadable)"
    status = data.get("status", "unknown")
    timestamp = data.get("timestamp", "unknown time")
    failed_step = data.get("failed_step")
    if status == "fail" and failed_step:
        return f"fail at `{failed_step}` ({timestamp})"
    return f"{status} ({timestamp})"


def _today_path() -> Path:
    return PROGRESS_DIR / f"{date.today().isoformat()}.md"


def _ensure_file(path: Path) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8")
    header = f"# {date.today().isoformat()}\n\n<!-- last-logged-commit:  -->\n"
    PROGRESS_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(header, encoding="utf-8")
    return header


def _append_auto_entry(path: Path, content: str) -> str:
    match = LAST_COMMIT_RE.search(content)
    last_commit = match.group(1) if match else ""
    commits = _commits_since(last_commit)
    changed = _changed_files()

    now = datetime.now().strftime("%H:%M:%S")
    lines = [f"### Auto — {now}", ""]
    if commits:
        lines.append("- Commits since last entry:")
        lines.extend(f"  - {c}" for c in commits)
    else:
        lines.append("- Commits since last entry: none")
    if changed:
        lines.append("- Files changed (working tree):")
        lines.extend(f"  - {c}" for c in changed)
    else:
        lines.append("- Files changed (working tree): none (clean)")
    lines.append(f"- Last `make check`: {_last_check_summary()}")
    entry = "\n".join(lines) + "\n\n"

    new_head = _current_head()
    marker = f"<!-- last-logged-commit: {new_head} -->"
    content = (
        content[: match.start()] + marker + content[match.end() :]
        if match
        else content + f"\n{marker}\n"
    )
    content += "\n" + entry
    path.write_text(content, encoding="utf-8")
    return content


def _needs_summary(content: str, session_id: str) -> bool:
    if not session_id:
        return False
    pattern = re.compile(rf"^## Summary \(session {re.escape(session_id)}\)", re.MULTILINE)
    return not pattern.search(content)


def main() -> int:
    try:
        payload: dict[str, Any] = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0

    # Hook A's append is deterministic bookkeeping and runs every time, even on a
    # continuation turn - only Hook B's *block* decision needs to respect
    # stop_hook_active, so a continuation turn can't be trapped in another block.
    path = _today_path()
    content = _ensure_file(path)
    content = _append_auto_entry(path, content)

    if payload.get("stop_hook_active"):
        return 0

    session_id = str(payload.get("session_id", ""))
    if _needs_summary(content, session_id):
        reason = (
            "Today's progress log has new activity but no closing summary for this "
            f"session yet. Append a '## Summary (session {session_id})' heading to "
            f"{path.relative_to(REPO_ROOT).as_posix()} with 3-5 lines: what was done, "
            "what was learned, what's next, and any blockers."
        )
        print(json.dumps({"decision": "block", "reason": reason}))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
