"""Tests for the decision_check.py Stop hook (ADR reminder on contract changes)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "decision_check.py"

CONTRACT_PATHS = [
    "engine/core/types.py",
    "engine/server/protocol.py",
    "engine/library/schema.sql",
    "pyproject.toml",
    "web/package.json",
    "CLAUDE.md",
]


def _run_hook(repo: Path, stop_hook_active: bool = False) -> subprocess.CompletedProcess[str]:
    payload = {
        "session_id": "test-session",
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


def _touch(repo: Path, relative_path: str) -> None:
    target = repo / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("changed\n", encoding="utf-8")


def test_no_changes_does_not_block(scratch_repo: Path) -> None:
    result = _run_hook(scratch_repo)
    assert result.stdout.strip() == ""


@pytest.mark.parametrize("contract_path", CONTRACT_PATHS)
def test_contract_change_without_adr_blocks(scratch_repo: Path, contract_path: str) -> None:
    _touch(scratch_repo, contract_path)

    result = _run_hook(scratch_repo)

    decision = json.loads(result.stdout)
    assert decision["decision"] == "block"
    assert "ADR" in decision["reason"]


def test_contract_change_with_adr_does_not_block(scratch_repo: Path) -> None:
    _touch(scratch_repo, "CLAUDE.md")
    _touch(scratch_repo, "docs/decisions/0099-example.md")

    result = _run_hook(scratch_repo)

    assert result.stdout.strip() == ""


def test_non_contract_change_does_not_block(scratch_repo: Path) -> None:
    _touch(scratch_repo, "README.md")

    result = _run_hook(scratch_repo)

    assert result.stdout.strip() == ""


def test_stop_hook_active_never_blocks_twice(scratch_repo: Path) -> None:
    _touch(scratch_repo, "CLAUDE.md")

    result = _run_hook(scratch_repo, stop_hook_active=True)

    assert result.stdout.strip() == ""


def test_repo_root_defaults_to_the_hooks_repo_not_the_working_directory(
    tmp_path: Path,
) -> None:
    # Regression: with CHORD_COACH_REPO_ROOT unset, Path("") is "." (and truthy), so the
    # hook checked <cwd> for contract changes whenever the shell sat in a subfolder.
    env = {k: v for k, v in os.environ.items() if k != "CHORD_COACH_REPO_ROOT"}
    code = (
        "import importlib.util;"
        f"spec = importlib.util.spec_from_file_location('decision_check', {str(HOOK)!r});"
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
