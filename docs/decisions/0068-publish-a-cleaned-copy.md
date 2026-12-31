# 0068. Publish a cleaned copy of the repo, under MIT

**Status:** Accepted
**Date:** 2026-12-31

## Context

ADR-0014 expected going public to be a visibility change. A check of the whole history
found no secrets, audio or databases. It did find the author's personal email on every
commit, a local folder path in one decision record, and daily progress logs, mostly
automatic entries, that read as a diary of the author's working days. There was no licence.

## Decision

Decided with the user on 2026-12-31:

- **A cleaned copy in a new repo**; the original stays private. The history was rewritten
  with `git filter-repo`: GitHub's noreply address replaces the email, and the folder path
  and `docs/progress/` are gone from every commit. The code, dates and commit messages are
  otherwise unchanged. 9 of the 100 commits touched only the logs, so 91 remain.
- **Progress logs stay local.** The hook still writes them, and git ignores them. The mic
  results that only a log held are now in ADR-0048.
- **MIT for the project's own code**, the same as BTC. Adapted and vendored work keeps its
  own notices, and the README says the test data has its own terms.

## Alternatives considered

- Rewriting the original in place: GitHub can keep serving old commits by their IDs.
- Changing the email for new commits only: the old ones would still show it.
- Publishing the logs, or only their summaries: they repeat the decision records, and
  can't be reliably taken back once public.
- Apache 2.0: longer, for little gain here. AGPL: puts off people who'd use or learn from
  the code. No licence: nobody could safely use it.

## Consequences

- Commit IDs differ from the private repo's, and the old CI runs stay there.
- New progress logs have no copy on GitHub; anything lasting belongs in an ADR or
  `docs/TASKS.md`.
- MIT can be changed for later versions, but not withdrawn from published ones.
