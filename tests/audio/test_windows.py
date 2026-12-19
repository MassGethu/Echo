"""Regression tests for window coverage and bounded audio quality."""

import numpy as np
import pytest

from canopy.audio.windows import quality_metrics, window_starts


@pytest.mark.parametrize(("samples", "expected"), [
    (0, []),
    (3, [0]),
    (8, [0]),
    (9, [0, 4]),
    (15, [0, 4, 8]),
])
def test_window_starts_cover_tail_once(samples, expected):
    assert list(window_starts(samples, length=8, hop=4)) == expected


def test_quality_distinguishes_silence_and_hard_clipping():
    silence = quality_metrics(np.zeros(100), 1000)
    clipped = quality_metrics(np.ones(100), 1000)
    clean = quality_metrics(np.full(100, 0.1), 1000)

    assert all(np.isfinite(value) for value in silence.values())
    assert silence["quality"] == clipped["quality"] == 0
    assert clipped["clipping_frac"] == 1
    assert clean["clipping_frac"] == 0
    assert 0 < clean["quality"] <= 1
