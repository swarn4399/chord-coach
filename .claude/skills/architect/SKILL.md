---
name: architect
description: "Sketch types, signatures, and module boundaries before writing non-trivial code, then check the finished implementation against that sketch before closing the task. Use for work with real design surface - a new ChordModel, the WS protocol, the library schema, the Explainer interface - where jumping straight to code risks locking in the wrong shape."
---

# Architect

Adapted from [pstack-claude](https://github.com/michael-denyer/pstack-claude)'s `architect`
skill (MIT licensed), trimmed to this project: no cross-references to pstack skills we
haven't adopted, and no other-harness platform mappings (Claude Code only here).

Before writing code for a task with real design surface, trace every part of the engine
the change touches (see the layer diagram in CLAUDE.md), then sketch two different shapes
for it - types, function signatures, which layer owns the new module - and pick the one
where:

- each piece of state has one owner,
- each task has one way to do it, and
- callers need to know the least about how it works.

Redesign instead of patching if the same workaround keeps showing up across tasks - that's
usually a sign the sketch chosen earlier was the wrong shape, not that the code needs one
more special case.

This mostly applies to tasks that touch `core/types.py`, the WS protocol, the DB schema,
the `ChordModel` or `Explainer` protocols, or introduce a new top-level module under
`engine/`. A test-only change, a bug fix, or a single new function behind an existing
interface doesn't need this - use judgment, and when unsure, sketch briefly rather than
skip it.

Before closing the task (the commit that makes `make check` green and closes the gate in
`docs/TASKS.md`), compare what actually got built against the sketch. If something was
implemented differently than planned, say so in the commit message or the task's ADR
(if one is warranted) rather than silently letting the sketch and the code drift apart -
the sketch is a record of intent, and it should still be true after the fact or it should
visibly say where it stopped being true.
