"""Exact grayscale decision under the faster per-channel reduction."""
import numpy as np
import pytest

from blindsight.modules.colors import _is_grayscale


def _prior(rgb):
    spread = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2).astype(np.int16)
    return float(spread.mean()) < 10.0


@pytest.mark.parametrize("spread,expected", [(0, True), (9, True), (10, False), (255, False)])
def test_grayscale_boundary(spread, expected):
    rgb = np.array([[[0, spread, 0], [spread, 0, spread]],
                    [[255, 255-spread, 255], [255-spread, 255, 255-spread]]],
                   dtype=np.uint8)
    assert _is_grayscale(rgb) is expected


def test_grayscale_matches_previous_for_noncontiguous_rgb():
    rng = np.random.default_rng(91721)
    base = rng.integers(0, 256, size=(173, 191, 3), dtype=np.uint8)
    mono = np.repeat(base[..., :1], 3, axis=2)
    mixed = mono.copy()
    mixed[::9, ::7, 1] = 255 - mixed[::9, ::7, 1]
    for rgb in (base, mono, mixed):
        for view in (rgb, rgb[::3, ::2], rgb[:, ::-1], rgb[..., ::-1]):
            assert _is_grayscale(view) == _prior(view)
