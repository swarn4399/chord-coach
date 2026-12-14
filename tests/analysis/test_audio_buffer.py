from __future__ import annotations

import numpy as np

from engine.analysis.audio_buffer import AudioBuffer


def test_an_empty_buffer_has_no_samples() -> None:
    buffer = AudioBuffer()

    assert len(buffer) == 0
    assert buffer.samples().dtype == np.float32
    assert buffer.samples().size == 0


def test_appended_chunks_read_back_in_order() -> None:
    buffer = AudioBuffer()
    buffer.append(np.array([0.1, 0.2], dtype=np.float32))
    buffer.append(np.array([0.3], dtype=np.float32))

    assert len(buffer) == 3
    np.testing.assert_array_equal(buffer.samples(), np.array([0.1, 0.2, 0.3], dtype=np.float32))
