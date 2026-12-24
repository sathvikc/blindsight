"""Lossless uint8 histogram median and deskew canvas checks."""
from __future__ import annotations

from unittest.mock import patch

import numpy as np
import pytest

import candidate as ocr


@pytest.mark.parametrize("values", [[0], [255], [0, 255], [0, 1], [1, 2],
                                    [255, 0, 255], [21, 80, 80, 90]])
def test_median_ranks(values):
    gray = np.array([values], dtype=np.uint8)
    assert ocr._median_luminance(gray) == int(np.median(gray))


@pytest.mark.parametrize("shape", [(1, 512), (333, 1), (77, 91), (80, 92), (1677, 1539)])
def test_median_uint8_seeded_and_strided(shape):
    rng = np.random.default_rng(870002)
    image = rng.integers(0, 256, shape, dtype=np.uint8)
    for gray in (image, image[:, ::-1], image[::2, ::2], image.T):
        assert ocr._median_luminance(gray) == int(np.median(gray))


@pytest.mark.parametrize("angle", [-17., 9., 0.])
def test_deskew_exact_pixels_and_mapper(angle):
    gray = np.random.default_rng(31246).integers(0, 256, (109, 177), dtype=np.uint8)
    expected, expected_map = None, None
    with patch.object(ocr, "_median_luminance", lambda a: int(np.median(a))):
        expected, expected_map = ocr._deskew_pass(gray, angle)
    actual, actual_map = ocr._deskew_pass(gray, angle)
    assert actual.size == expected.size
    assert actual.tobytes() == expected.tobytes()
    for x,y in ((0., 0.), (13.25, 9.5), (100., 100.)):
        assert actual_map(x,y) == expected_map(x,y)


def test_non_uint8_fallback_retains_prior_behavior():
    gray = np.array([[0.5, 3.5, 7.5]], dtype=np.float32)
    assert ocr._median_luminance(gray) == int(np.median(gray))
