# 0011. Device and compute budget: laptop + localhost, Kaggle for batches

**Status:** Accepted
**Date:** 2026-12-09

## Context

The development machine is a laptop (i7-1165G7, 16 GB RAM, no GPU). BTC inference is
CPU-feasible; anything heavier (training, batch eval) is not comfortable locally.

## Decision

Develop and run everything at localhost on the laptop. Any training or batch evaluation
runs on Kaggle's free GPU/TPU tier instead of locally. Hosting after v1 moves to a
Hugging Face Space.

## Alternatives considered

- Buy/rent a GPU for training — unnecessary cost for a personal v1 tool that only
  needs CPU-feasible inference day to day.
- A cloud VM instead of an HF Space for hosting — deferred; HF Spaces is free at this
  scale and the roadmap already treats hosting as an additive seam (§5).

## Consequences

Model fine-tuning work (BTC fine-tune, LLM fine-tune milestones) is written to run as a
Kaggle notebook/job, not assumed to run inline in this repo's CI or on the laptop.
