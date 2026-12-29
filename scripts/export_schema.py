#!/usr/bin/env python3
"""Exports the core contract types, the WebSocket protocol messages and the `/songs`
responses as one JSON Schema.

Writes to .cache/contracts.schema.json (a build artifact, not committed - see
.gitignore). `make gen-types` feeds this into json-schema-to-typescript to produce
web/src/api/generated-types.ts; `make check` regenerates it fresh each time to catch
drift between engine/core/types.py or engine/server/protocol.py and the committed TS file (see
scripts/check_types_gen.py).

Uses "serialization" mode: the schema describes what `.model_dump_json()` actually
produces (e.g. a default_factory id field is always present on the wire), which is
what a TypeScript consumer of that JSON needs, not what's required to *construct* one
of these models in Python.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import BaseModel
from pydantic.json_schema import models_json_schema

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = REPO_ROOT / ".cache" / "contracts.schema.json"


def _load_models() -> tuple[type[BaseModel], ...]:
    # Imported lazily so this script can report a clear error if the contract modules
    # don't import cleanly, rather than a bare traceback.
    from engine.core.types import (
        Analysis,
        AudioClip,
        ChordAlternative,
        ChordEvent,
        ChordLabel,
        Correction,
        FrameProbs,
        Key,
        KeyStretch,
        Pattern,
        Section,
        Song,
    )
    from engine.server.protocol import (
        ChartMessage,
        ErrorMessage,
        StartMessage,
        StopMessage,
        StoppedMessage,
    )
    from engine.server.songs import FixChord, OpenedSong, RenameSong, SongListing

    return (
        Song,
        AudioClip,
        FrameProbs,
        ChordAlternative,
        ChordEvent,
        Section,
        Key,
        KeyStretch,
        ChordLabel,
        Pattern,
        Analysis,
        Correction,
        StartMessage,
        StopMessage,
        ChartMessage,
        StoppedMessage,
        ErrorMessage,
        SongListing,
        OpenedSong,
        RenameSong,
        FixChord,
    )


def _strip_field_titles(definitions: dict[str, object]) -> None:
    """Drop pydantic's auto-generated per-field "title" (e.g. "Bass Pitch Class").

    json-schema-to-typescript emits a separate named type alias for any field schema
    that carries its own "title", which turns a six-interface file into dozens of
    one-line aliases. The definitions' own top-level titles (which name the generated
    interfaces - "Song", "ChordEvent", ...) are left alone.
    """
    defs = definitions.get("$defs", {})
    if not isinstance(defs, dict):
        return
    for value in defs.values():
        if not isinstance(value, dict):
            continue
        properties = value.get("properties", {})
        if isinstance(properties, dict):
            for field_schema in properties.values():
                if isinstance(field_schema, dict):
                    field_schema.pop("title", None)


def build_schema() -> dict[str, object]:
    models = _load_models()
    _individual, definitions = models_json_schema(
        [(model, "serialization") for model in models],
        title="ContractTypesRoot",
    )
    _strip_field_titles(definitions)
    return definitions


def write_schema() -> Path:
    """Builds the schema and writes it to OUTPUT_PATH. Returns that path."""
    schema = build_schema()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return OUTPUT_PATH


def main() -> int:
    try:
        path = write_schema()
    except ImportError as exc:
        print(f"Could not import the contract types: {exc}", file=sys.stderr)
        return 1

    print(f"Wrote {path.relative_to(REPO_ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
