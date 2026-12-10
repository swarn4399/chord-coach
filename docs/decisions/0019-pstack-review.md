# 0019. pstack-claude reviewed; `architect` and `deslop` adopted, adapted

**Status:** Accepted
**Date:** 2026-12-09

## Context

[0015](0015-tooling-extras.md) approved a **read-only review** of `pstack-claude`
([michael-denyer/pstack-claude](https://github.com/michael-denyer/pstack-claude), MIT)
in task 0.4, with installing anything requiring a separate explicit OK - skills and
hooks are executable instructions from a third party, not inert documentation.

The review: fetched the repo's file tree, then read the actual content of
`plugins/pstack/skills/architect/SKILL.md` and `plugins/pstack/skills/deslop/SKILL.md`
(the two skills the original roadmap named as likely candidates), plus the plugin
manifest and `plugins/pstack/hooks/hooks.json`.

Findings:

- `architect` and `deslop` are both plain markdown instructions in their frontmatter
  (`name` + `description` only) - no hooks declared, so neither one is "executable"
  beyond Claude following the written guidance.
- The **pstack plugin as a whole** is much bigger than those two files: it bundles a
  `SessionStart` hook (`hooks/session-start.sh`, injecting "pstack routing" context on
  every session start) plus `pre-tool-use.sh`, per-harness context scripts, and dozens
  of other skills (`arena`, `babysit`, `ketchup`, `poteto-mode`, …) not relevant here.
  This confirmed the roadmap's caution was warranted: installing the plugin or its
  marketplace entry would pull in that whole surface for two files' worth of value.

## Decision

Adopted **adapted** versions of both skills as new files authored in this repo,
crediting the source, not installed via the pstack plugin/marketplace:

- [`.claude/skills/architect/SKILL.md`](../../.claude/skills/architect/SKILL.md) -
  sketch types/signatures/module boundaries before non-trivial work, check the
  finished implementation against the sketch before closing the task.
- [`.claude/skills/deslop/SKILL.md`](../../.claude/skills/deslop/SKILL.md) - a
  pre-commit self-review pass for AI-generated slop (unnecessary comments, atypical
  defensive code, `Any`/`type: ignore` used to dodge mypy, speculative abstractions),
  run against `make check` as this project's own verification step.

Both were rewritten, not copy-pasted: stripped of cross-references to pstack skills
not adopted here (e.g. `architect`'s pointer to `arena` for contested designs) and of
platform-mapping sections for harnesses other than Claude Code.

## Alternatives considered

- Install the `pstack` plugin via its marketplace entry - rejected per the findings
  above: brings in a `SessionStart` hook and other scripts never reviewed, for value
  this project only wants two skills' worth of.
- Vendor the two skill files verbatim instead of adapting them - rejected: the
  originals reference other pstack skills and multi-harness platform mappings that
  don't apply here, which would be confusing dead weight in this repo.
- Adopt only `deslop` - considered, since this project's existing Plan-mode workflow
  (Explore → Plan agent → written plan → user approval) already does a "design before
  code" pass for non-trivial tasks, overlapping with what `architect` adds. Decided
  against: `architect`'s mid-implementation check (compare the finished unit against
  the saved sketch before closing the task) isn't something the planning workflow
  already does, so it still adds something distinct.

## Consequences

Neither skill is mandatory for every task - `architect` is for work with real design
surface (a new `ChordModel`, the WS protocol, the schema, a new top-level `engine/`
module); `deslop` is a self-review pass before each task's closing commit. No plugin
or marketplace entry was installed, so there's nothing to audit beyond these two files
if the decision is revisited later.
