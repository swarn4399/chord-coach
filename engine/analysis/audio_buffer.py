"""A recording's samples as they stream in over the WebSocket (ADR-0041).

One `AudioBuffer` per connection, one connection per recording. Pure: no I/O. Lives in
`analysis` so the progressive re-analysis (task 3.3) can read it without reaching up
into `server`.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


class AudioBuffer:
    """Mono float32 samples, appended chunk by chunk and joined when read."""

    def __init__(self) -> None:
        self._chunks: list[NDArray[np.float32]] = []
        self._length = 0

    def append(self, samples: NDArray[np.float32]) -> None:
        self._chunks.append(samples)
        self._length += len(samples)

    def samples(self) -> NDArray[np.float32]:
        """Everything received so far, as one array."""
        if not self._chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(self._chunks)

    def __len__(self) -> int:
        return self._length
