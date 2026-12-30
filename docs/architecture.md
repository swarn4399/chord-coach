# Architecture

The target directory layout and the layering rule CLAUDE.md enforces, plus why each
future milestone in the roadmap is additive rather than a rewrite under this design.

This is the *shape* of the system, not its progress — see
[`docs/TASKS.md`](TASKS.md) for what's actually built so far, and
[`docs/decisions/`](decisions/) for the reasoning behind any specific piece of it.

## Directory layout

```
engine/
  core/        types.py — Song, AudioClip, FrameProbs, ChordEvent, Section, Key, KeyStretch, ChordLabel, Pattern, Analysis, Correction (pydantic, versioned)
  models/      base.py ChordModel (protocol) · registry.py · btc.py · chordino.py
  analysis/    pure: beats, segment, stabilize, vocab, sections, corrections, audio_buffer, tone (mic recordings)
  theory/      pure: chords, key (+ chord_key_table, generated), numerals, patterns, explanations (fixed texts)
  library/     repo.py (only DB access; recognises a re-uploaded file by its hash) · schema.sql · migrations/
  server/      app.py · protocol.py (versioned WS messages) · songs.py (library routes) · progressive.py (live charts)
  cli.py       `chord-coach analyze` - a second adapter beside server (ADR-0029)
  pipeline.py  model -> beats -> segment(), shared by server and cli (ADR-0032)
web/src/       capture/ (AudioWorklet) · api/ (generated types) · player/ · chart/ · library/ · theory/ (switch, pattern lane, explanation card)
eval/          harness, datasets, baseline.json, kaggle/
```

## Layer rule

```
core  <-  analysis / theory / models  <-  library / pipeline  <-  server / cli  <-  web
```

A layer may import anything below it, never above. `analysis`, `theory` and `models`
are independent siblings - none of the three may import either of the others.
`analysis` and `theory` are pure (no I/O, no database, no network); `models` is the
one exception, since a `ChordModel` inherently reads a checkpoint and the audio it's
given (ADR-0022). Enforced mechanically by `import-linter`, not just by convention -
see CLAUDE.md's Architecture rules for the full statement and `pyproject.toml`'s
`[tool.importlinter]` contract.

## Future milestones and the seam that makes each one additive

The roadmap beyond v1 (phone capture over Wi-Fi, Shazam-style lookup, fine-tuning BTC
or the theory explainer, hosting on a Hugging Face Space) is designed in from day
one as stable seams, so each one is an addition later rather than a refactor now.

| Future milestone | Seam that makes it additive |
|---|---|
| Phone over Wi-Fi | Capture already lives in the browser (ADR-0002, ADR-0003). Only HTTPS config and host binding change. |
| HF Space hosting | `server` is a thin adapter over a pure engine. Config via env vars, no localhost assumptions (ADR-0011). |
| Shazam lookup | Fingerprints stored from Slice 4. Lookup is a new route over `repo.py`. |
| BTC fine-tune | `ChordModel` registry (deferred until a second model exists to register alongside BTC - ADR-0023). Corrections stored as labeled data (ADR-0008). Eval gate proves improvement. |
| LLM explainer, then a fine-tuned one | `Explainer` protocol in a new `engine/explain/` layer, the only one to use the network (task 5.4b, ADR-0061). The rule engine generates training pairs and validates outputs. |
| Transpose | `ChordEvent` stores pitch classes, not strings (ADR-0020). Transposition is a pure function. |
| Schema changes | Versioned pydantic types (`CONTRACTS_SCHEMA_VERSION`, ADR-0020) and a versioned WS protocol from day one. All DB access through `repo.py`, so adding migrations later touches one module (ADR-0015). |
