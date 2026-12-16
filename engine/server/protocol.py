"""WebSocket protocol v2 for `/record`: one connection streams one mic recording.

The page sends a `StartMessage` (text), then binary frames of float32 little-endian
22.05 kHz mono samples, then a `StopMessage` (ADR-0041). While audio arrives the server
re-analyses it every ~5 s and sends a `ChartMessage`; after `stop` it replies
`StoppedMessage` with the number of samples it buffered and the final chart (ADR-0042).
Anything else gets an `ErrorMessage` and the server closes the connection.

Changing any message here is a contract change under CLAUDE.md's Contract rules: it
needs an ADR and a bump to PROTOCOL_VERSION (and the `Literal` that mirrors it). The
TypeScript types are generated from these models by `make gen-types`.
"""

from __future__ import annotations

from typing import Annotated, Final, Literal

from pydantic import Field, TypeAdapter

from engine.core.types import Analysis, AudioClip, ContractModel

PROTOCOL_VERSION: Final[int] = 2

# The rate the engine analyses at; the browser resamples to it (ADR-0003, ADR-0039).
SAMPLE_RATE_HZ: Final[int] = 22050


class StartMessage(ContractModel):
    """Opens a recording. The server checks `protocol_version` before anything else, so
    a page on another version gets a clear error rather than a validation failure."""

    type: Literal["start"] = "start"
    protocol_version: Literal[2]
    clip: AudioClip


class StopMessage(ContractModel):
    """Ends the recording; no audio may follow."""

    type: Literal["stop"] = "stop"


class ChartMessage(ContractModel):
    """The chart so far, sent after each re-analysis pass while recording.

    Always the whole chart, in both views. A chord ending at or before
    `committed_until` (seconds) is committed and won't change until `stop`; later ones
    are provisional and may.
    """

    type: Literal["chart"] = "chart"
    analysis: Analysis
    committed_until: float = Field(ge=0)


class StoppedMessage(ContractModel):
    """The server's reply to `stop`: how many samples it buffered, and the final chart
    from a full pass over the whole recording, which replaces every earlier chart."""

    type: Literal["stopped"] = "stopped"
    samples: int = Field(ge=0)
    analysis: Analysis


class ErrorMessage(ContractModel):
    """Why the server is closing the connection."""

    type: Literal["error"] = "error"
    message: str = Field(min_length=1)


ClientMessage = Annotated[StartMessage | StopMessage, Field(discriminator="type")]
CLIENT_MESSAGE: Final = TypeAdapter[StartMessage | StopMessage](ClientMessage)
