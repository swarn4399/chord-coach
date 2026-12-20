# 0008. Library schema: SQLite, corrections stored separately from the chart

**Status:** Accepted; storing raw frame probabilities is reversed by [0049](0049-library-schema-v1.md)
**Date:** 2026-12-09

## Context

The tool needs to persist songs for reopening and needs user corrections to feed a
future eval set and model fine-tuning, without losing the model's original output.

## Decision

SQLite stores song metadata, a Chromaprint fingerprint, raw per-frame chord
probabilities, the derived chart, and corrections — **corrections in a separate table**
from the chart.

## Alternatives considered

- Store only the final chart — loses the ability to re-derive a better chart later
  without re-running the model, and loses data needed for BTC fine-tuning.
- Store corrections inline on the chart table — makes "corrections feed back into the
  eval set" (task 4.6) harder to query, and overwrites the model's original output
  once a user edits it.

## Consequences

Raw frame probabilities make re-segmentation or re-thresholding possible without
re-running the model. Separate corrections are what let task 4.6 turn them into
eval/training data without touching the chart table's shape.
