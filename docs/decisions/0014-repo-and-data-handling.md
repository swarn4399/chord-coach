# 0014. Repository location, visibility, and data handling

**Status:** Accepted; how the repo goes public is superseded by [0068](0068-publish-a-cleaned-copy.md)
**Date:** 2026-12-09

## Context

The repo needed a home, a visibility setting, and a policy on what never gets
committed (audio is often copyrighted; a local SQLite DB and `.env` are
machine-specific).

## Decision

The repo lives in a local folder, hosted as a **private**
GitHub repo under `swarn4399`, made **public at v1**. Audio files, the SQLite DB, and
`.env` are all git-ignored.

## Alternatives considered

- Public from day one — rejected: early scaffolding and in-progress eval numbers
  aren't ready for a portfolio audience.
- Tracking audio/DB via Git LFS for reproducibility — rejected: bloats the repo and
  risks committing copyrighted audio.

## Consequences

The eventual "make it public" step (Slice 6) is a visibility flag change, not a
restructuring, because nothing sensitive was ever tracked in the first place.
