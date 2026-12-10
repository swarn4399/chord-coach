# 0020. Core contract types and the Python-to-TS generation pipeline

**Status:** Accepted
**Date:** 2026-12-09

## Context

Task 0.5 asked for `engine/core/types.py` - the `Song`, `AudioClip`, `FrameProbs`,
`ChordEvent`, `Analysis`, `Correction` types named in §5 of the roadmap - plus
generated TypeScript types, gated by a round-trip test (Python → JSON → TS
type-check). This is real design surface (the shared contract every other layer
depends on), so it went through an `architect`-style sketch pass before writing code;
this ADR records the shapes chosen and why, per CLAUDE.md's Contract rules.

## Decision

**Shared base (`ContractModel`):** every type is a frozen (`model_config =
ConfigDict(frozen=True, extra="forbid")`) pydantic model. Frozen so a contract value
can't be silently mutated after construction once it's passed between layers;
`extra="forbid"` so a typo'd or stale field is a validation error, not silently
dropped. List-like fields use `tuple[...]` rather than `list[...]`, since a `list`
attribute is still mutable in place even on a frozen model.

**`ChordEvent.root_pitch_class` is an integer 0-11, not a note-name string.** This is
forced, not optional: §5's seam table says "Transpose | `ChordEvent` stores pitch
classes, not strings. Transposition is a pure function" as a stable seam designed in
from day one. Note-name spelling (C# vs Db) depends on the surrounding key, which is a
Slice-5 theory-layer concern - `ChordEvent` doesn't try to solve it.

**`Analysis` references `song_id: str`, not an embedded `Song`.** Each piece of state
has one owner: `Song` owns a song's metadata, `Analysis` owns the chart derived from
it. Embedding would let a song's title go stale inside every past analysis if it's
ever edited.

**`Correction` wraps `original: ChordEvent` and `corrected: ChordEvent`,** rather than
duplicating root/quality/bass fields a second time. One definition of "what a chord
event looks like," reused; `Correction` just snapshots it twice.

**`AudioClip` carries no waveform data** - only `sample_rate_hz`, `channels`,
`source`, `duration_seconds`. Per ADR-0002/0003, the actual PCM travels as a separate
binary WebSocket frame; this is the metadata header alongside it, not the samples
(which would also make this type unusable for JSON Schema → TS generation at any real
song length).

**Versioning:** a single module-level `CONTRACTS_SCHEMA_VERSION` constant, not a
per-instance `schema_version` field on every model. There's no migration framework yet
(ADR-0015 explicitly dropped one) and nothing currently compares versions at runtime -
a per-field version would be the speculative abstraction CLAUDE.md's Rule #1 warns
against. The constant is a marker for "something in this module changed," enforced by
the `decision_check.py` hook (0.4): editing `types.py` without touching
`docs/decisions/` blocks the session's stop.

**Ids are `str` UUIDs** (`default_factory` on each model), not integers. This decouples
a contract value's identity from whether or how it's persisted - `schema.sql` doesn't
exist until Slice 4, and nothing here should need to change if Slice 4 picks a
different primary-key strategy.

**Generation pipeline** (`engine/core/types.py` → `web/src/api/generated-types.ts`):

```
engine/core/types.py
  -> scripts/export_schema.py   (pydantic models_json_schema, "serialization" mode)
  -> .cache/contracts.schema.json   (build artifact, gitignored)
  -> json-schema-to-typescript (json2ts CLI)
  -> web/src/api/generated-types.ts   (committed)
```

"Serialization" mode because the schema should describe what `.model_dump_json()`
actually produces (what a TS consumer receives), not what's required to *construct* a
model in Python.

**The round trip itself** (`web/src/api/generated-fixtures.ts`): one real,
pydantic-validated example of each type (`scripts/sample_contracts.py`), dumped with
`.model_dump(mode="json")`, and embedded as a TypeScript literal explicitly annotated
with its generated interface:

```ts
export const sampleSong: Song = { "id": "sample-song-0001", "title": "Autumn Leaves", ... };
```

If `types.py`'s shape and the generated TS interface ever disagree, `tsc -b` (run by
`npm run typecheck`, part of `make check`) fails to compile this file. A small vitest
file (`round-trip.test.ts`) exercises the same fixtures at runtime as a second signal.
Fixture ids are **fixed, made-up strings**, not the usual random `default_factory` -
regenerating with a fresh random id every run would make `make check`'s drift check
(below) report "stale" on every single run even with no real change.

**Drift enforcement:** `make check` runs `scripts/check_types_gen.py` (the
`check-types-gen` Makefile target), which regenerates both committed files into a temp
directory and diffs them against what's committed, failing loudly if they differ. This
is what makes "regenerate and commit" an enforced step rather than a suggestion
developers can forget.

## Alternatives considered

- `ChordEvent.chord_label: str` (e.g. `"Cmaj9"`) instead of a pitch class - rejected
  outright: it directly violates the already-approved Transpose seam in §5, not just a
  design preference.
- Embedding `Song` inside `Analysis`, and duplicating `ChordEvent`'s fields inside
  `Correction` - both rejected for the "one owner of each piece of state" reason above.
- A per-instance `schema_version` field on every contract type - rejected now as
  premature; the module-level constant plus the ADR-hook is enough until an actual
  migration mechanism exists to act on a per-instance version.
- Hand-writing a JSON-Schema-to-TypeScript converter instead of using
  `json-schema-to-typescript` - rejected: a mature, widely-used tool already solves
  this well; reinventing it would be the speculative-effort Rule #1 warns against.
- A committed JSON Schema artifact as the source of truth alongside the TS file -
  rejected: `engine/core/types.py` is the one source of truth; the JSON Schema is a
  disposable intermediate, kept in `.cache/` (gitignored) and rebuilt on demand.

## Known limitation

Pydantic's JSON Schema generator marks any field with a default (including
`default_factory`) as not `required`, even in `"serialization"` mode - so every
generated `id` field is typed `id?: string` in TypeScript, though the real wire format
always includes a concrete id after construction. This doesn't break anything (an
always-present value still satisfies an optional property), just makes the generated
type slightly looser than the true guarantee. Not worth fighting pydantic's schema
generator over; noted here so it isn't mistaken for a bug later.

## Consequences

`engine/core` now has its first two dependents it didn't have before: `pydantic` (the
project's first runtime dependency) and, on the web side, `json-schema-to-typescript`
(dev-only). Both are mature, narrowly-scoped choices for exactly the job named in this
task - not dependencies picked ahead of need.
