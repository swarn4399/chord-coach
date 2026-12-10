"""Accuracy evaluation: scores a chord model against annotated songs with mir_eval.

Sits outside `engine/` (docs/architecture.md): it drives the pipeline the same way the
CLI and server will, through `engine.models.registry` and `engine.analysis`. See ADR-0027.
"""
