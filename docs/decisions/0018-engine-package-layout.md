# 0018. `engine` as the Python import root; layer packages created in 0.2

**Status:** Accepted
**Date:** 2026-12-09

## Context

Two related scaffolding questions came up while building the foundation (tasks 0.1
and 0.2), ahead of the tasks that give these packages real content:

1. What is the Python import root for the layer rule in CLAUDE.md
   (`core <- analysis/theory/models <- library <- server`)?
2. Task 0.1 deliberately avoided creating `core/`, `analysis/`, etc. as empty
   directories, since those are filled by later tasks (0.5 onward). But task 0.2's
   own gate — "a deliberate boundary violation fails `make check`" — isn't testable
   with import-linter unless those packages already exist as real, importable
   modules to violate a boundary *between*.

## Decision

The import root is the top-level package `engine` (`engine/__init__.py`), so the
layers are `engine.core`, `engine.analysis`, `engine.theory`, `engine.models`,
`engine.library`, `engine.server`. All six layer packages were created in task 0.2,
each holding only a one-line docstring describing what belongs there — no business
logic, no classes, no speculative abstractions.

## Alternatives considered

- Wait until each layer's own task (0.5, 1.x, 4.x, 5.x) to create its package —
  rejected for 0.2 specifically: it would leave the import-linter contract unable to
  reference real modules, making the gate ("a deliberate violation fails `make
  check`") untestable until much later in the roadmap, which defeats the point of
  setting up the enforcement now.
- A flat `src/` layout instead of a named top-level package — rejected: the
  architecture diagram in §5 of the roadmap already names `engine/` as the package
  root, and `core <- analysis/...` reads most naturally as `engine.core <-
  engine.analysis`.

## Consequences

The six `__init__.py` files are the approved §5 directory layout being instantiated,
not new feature code — each later task (0.5's `core/types.py`, 1.1's `models/btc.py`,
etc.) adds files inside an already-existing, already-enforced package rather than
creating the package itself.
