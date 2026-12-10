# 0015. Tooling extras approved under Rule #1, and what was dropped

**Status:** Accepted
**Date:** 2026-12-09

## Context

A few tooling additions and a third-party skill bundle (pstack-claude) came up during
planning and needed an explicit yes/no rather than being silently adopted or ignored.

## Decision

**Approved:** gitleaks (secret scanning), import-linter (layer enforcement), generated
TypeScript types from the Python contract types, and a **read-only review** of
pstack-claude's skills — installing any of them needs a separate explicit OK (see
task 0.4).

**Dropped:** a test-coverage-percentage floor, and a formal DB migrations framework —
schema changes instead go through a single `schema.sql` plus a conversation with the
user the first time the schema actually needs to change.

## Alternatives considered

- Adopting pstack-claude wholesale — rejected: it's a third-party skill/hook bundle,
  and skills/hooks are executable instructions, so each piece needs to earn its place
  individually.
- A coverage-percentage gate — rejected as a vanity metric that doesn't suit tasks
  gated by musical correctness (🎧) instead.
- Adopting Alembic or similar now — rejected as premature for a single-developer
  SQLite app with no deployed data yet to migrate.

## Consequences

Task 0.4 will produce its own ADR once pstack-claude is actually reviewed, and a future
ADR will record whatever migration approach gets chosen if/when the schema first
changes.
