---
name: deslop
description: "Review the diff for the current task against its base and remove AI-generated code slop before the task's closing commit. Run this as a self-review pass, not something the user has to ask for."
---

# Remove AI code slop

Adapted from [pstack-claude](https://github.com/michael-denyer/pstack-claude)'s `deslop`
skill (MIT licensed), trimmed to this project's own tooling.

Before the task's closing commit, diff the current changes against the branch's base (or
the last commit, if working directly on `main`) and look for AI-generated slop introduced
in this task. Include uncommitted changes.

## Focus areas

- Comments that restate what the code already says, or that don't match the comment
  density of the surrounding file.
- Defensive checks or `try`/`except` blocks that are unusual for this codebase's trusted,
  internal code paths - CLAUDE.md's "Do not over-engineer for improbable edge cases" rule
  (Rule #1) applies here directly.
- `# type: ignore` or an `Any` used only to dodge a real mypy error instead of fixing the
  types.
- Deeply nested code that a guard clause or early return would flatten.
- Speculative abstractions: a protocol, base class, or config option with exactly one
  implementation and no second one coming in this task.
- Anything else inconsistent with the style of the file and the rest of `engine/` or
  `web/src/`.

## Guardrails

- Keep behavior unchanged unless this pass surfaces a genuine bug - if it does, treat that
  as a separate finding (CLAUDE.md: bug fix needs a failing test first), not something to
  quietly fix inline.
- Prefer minimal, targeted edits over broad rewrites.
- After editing, rerun `make check` and report the result. Revert any edit that makes it
  fail.
- Keep the summary of what changed to 1-3 sentences.
