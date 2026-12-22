# 0056. Crashes say what happened, and a stale server is named

**Status:** Accepted
**Date:** 2026-12-22

## Context

In task 4.5 a server from the day before still held port 8000 with code from before
contract v4, and its `--reload` had missed the change. The page expected a `corrections`
field the server didn't send, crashed while drawing, and went blank. The only clue was in
the browser's developer console. `GET /health` (ADR-0044) said the server was up, but not
which code it ran.

## Decision

Decided with the user on 2026-12-21, as task 4.7:

- **One error boundary around the whole page** (`web/src/ErrorBoundary.tsx`, wrapping
  `<App />` in `main.tsx`). A drawing error shows "Something went wrong on this page.",
  the error text, the hint "If you just updated the code, restart the server
  (`make serve`) and reload." and a **Reload page** button. Songs and fixes are on the
  server, so reloading loses only the playback position.
- **`/health` reports `contracts_version`**, the engine's `CONTRACTS_SCHEMA_VERSION`.
  `make gen-types` writes the same number into `web/src/api/generated-vocab.ts` as
  `CONTRACTS_VERSION`, so `check_types_gen` keeps it current. `useServerStatus` reports
  `'online'`, `'offline'` or `'outdated'`. When the server is outdated (it answers, but with
  another version or none), the page shows "The server is running older code than this
  page. Restart it (`make serve`) and reload." Everything stays enabled, because an
  outdated server may still work for most things.
- **Not a contract change.** `/health` is a plain HTTP route, not one of CLAUDE.md's
  three contracts, so no version is bumped. Adding a field to its answer is recorded here.

## Alternatives considered

- **Smaller boundaries around each part** (chord panel, song list, player): a crash in one
  would leave the rest usable, but each needs its own fallback and tests, and once part
  of the page's state is broken, reloading is the right move anyway.
- **The git commit hash, taken when each side starts:** it catches every change, but the
  page and the server start at different times, so it would warn after nearly every
  commit with nothing wrong.
- **The package version (0.1.0):** it's never bumped, so it would never differ.
- **Checking every server answer's shape on the page** (a library like zod): it catches
  more and names the missing field, but adds a dependency and a second copy of every type.

The limit: a stale server with the same contracts version isn't noticed. Its answers
still have the shapes the page expects, and if it does crash the page, the error
boundary says so. Why the 4.5 server's `--reload` missed the change wasn't looked into.
If it happens again, the warning makes it obvious, and that's when to dig into the cause.
