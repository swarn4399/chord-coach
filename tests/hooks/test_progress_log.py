"""Tests for the progress_log.py Stop hook (daily log append + summary reminder)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "progress_log.py"


def _run_hook(
    repo: Path, session_id: str = "test-session", stop_hook_active: bool = False
) -> subprocess.CompletedProcess[str]:
    payload = {
        "session_id": session_id,
        "transcript_path": str(repo / "transcript.jsonl"),
        "cwd": str(repo),
        "permission_mode": "default",
        "hook_event_name": "Stop",
        "stop_hook_active": stop_hook_active,
    }
    env = {**os.environ, "CHORD_COACH_REPO_ROOT": str(repo)}
    return subprocess.run(
        ["uv", "run", "python", str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )


def _today_file(repo: Path) -> Path:
    return repo / "docs" / "progress" / f"{date.today().isoformat()}.md"


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    return result.stdout


def test_first_run_creates_file_and_blocks_for_summary(scratch_repo: Path) -> None:
    result = _run_hook(scratch_repo, session_id="session-a")

    progress_file = _today_file(scratch_repo)
    assert progress_file.exists()
    content = progress_file.read_text(encoding="utf-8")
    assert "### Auto" in content
    assert "Commits since last entry: none" in content
    assert "(not run yet)" in content

    decision = json.loads(result.stdout)
    assert decision["decision"] == "block"
    assert "session-a" in decision["reason"]
    assert "Summary" in decision["reason"]


def test_summary_present_stops_blocking(scratch_repo: Path) -> None:
    _run_hook(scratch_repo, session_id="session-b")
    progress_file = _today_file(scratch_repo)
    with progress_file.open("a", encoding="utf-8") as f:
        f.write("\n## Summary (session session-b)\n- did the thing\n")

    result = _run_hook(scratch_repo, session_id="session-b")

    assert result.stdout.strip() == ""
    content = progress_file.read_text(encoding="utf-8")
    assert content.count("### Auto") == 2


def test_stop_hook_active_still_appends_but_never_blocks(scratch_repo: Path) -> None:
    result = _run_hook(scratch_repo, session_id="session-c", stop_hook_active=True)

    assert result.stdout.strip() == ""
    content = _today_file(scratch_repo).read_text(encoding="utf-8")
    assert "### Auto" in content


def test_the_log_ends_with_exactly_one_newline(scratch_repo: Path) -> None:
    _run_hook(scratch_repo)
    _run_hook(scratch_repo)

    content = _today_file(scratch_repo).read_text(encoding="utf-8")
    assert content.endswith("\n")
    assert not content.endswith("\n\n")


def test_last_check_result_is_included(scratch_repo: Path) -> None:
    cache_dir = scratch_repo / ".cache"
    cache_dir.mkdir()
    (cache_dir / "last_check.json").write_text(
        json.dumps(
            {"timestamp": "2026-01-01T00:00:00+00:00", "status": "pass", "failed_step": None}
        ),
        encoding="utf-8",
    )

    _run_hook(scratch_repo, session_id="session-d")

    content = _today_file(scratch_repo).read_text(encoding="utf-8")
    assert "pass (2026-01-01T00:00:00+00:00)" in content


def test_changed_files_listed_excluding_progress_dir(scratch_repo: Path) -> None:
    (scratch_repo / "engine" / "core").mkdir(parents=True)
    (scratch_repo / "engine" / "core" / "types.py").write_text("x = 1\n", encoding="utf-8")

    _run_hook(scratch_repo, session_id="session-e")

    content = _today_file(scratch_repo).read_text(encoding="utf-8")
    assert "engine/core/types.py" in content
    # The log's own bookkeeping write should never list itself as "changed".
    assert "docs/progress/" not in content.split("Files changed")[1].split("- Last")[0]


def test_modified_tracked_file_path_is_not_truncated(scratch_repo: Path) -> None:
    # Regression test: `git status --porcelain` lines for a modified-but-unstaged
    # tracked file start with a literal leading space (" M README.md"). A naive
    # .strip() on the whole multi-line git output eats exactly that one leading
    # space off the first line, which previously shifted the fixed-column slice
    # and truncated the first character of the path.
    (scratch_repo / "README.md").write_text("changed content\n", encoding="utf-8")

    _run_hook(scratch_repo, session_id="session-g")

    content = _today_file(scratch_repo).read_text(encoding="utf-8")
    assert "  - README.md" in content


def test_commits_since_last_entry_are_listed(scratch_repo: Path) -> None:
    _run_hook(scratch_repo, session_id="session-f")

    (scratch_repo / "NEWFILE.md").write_text("hello\n", encoding="utf-8")
    _git(scratch_repo, "add", "-A")
    _git(scratch_repo, "commit", "-q", "-m", "add a new file")

    result = _run_hook(scratch_repo, session_id="session-f")

    content = _today_file(scratch_repo).read_text(encoding="utf-8")
    assert "add a new file" in content
    assert result  # second call's exit code already asserted via check=True


def test_repo_root_defaults_to_the_hooks_repo_not_the_working_directory(
    tmp_path: Path,
) -> None:
    # Regression: with CHORD_COACH_REPO_ROOT unset, Path("") is "." (and truthy), so the
    # log landed in <cwd>/docs/progress/ whenever the session's shell sat in a subfolder.
    env = {k: v for k, v in os.environ.items() if k != "CHORD_COACH_REPO_ROOT"}
    code = (
        "import importlib.util, sys;"
        f"spec = importlib.util.spec_from_file_location('progress_log', {str(HOOK)!r});"
        "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module);"
        "print(module.REPO_ROOT.resolve())"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )

    assert Path(result.stdout.strip()) == HOOK.parents[2]
