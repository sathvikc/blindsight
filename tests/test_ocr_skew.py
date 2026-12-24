"""Skew detection must see the same ink geometry without materializing every point."""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from blindsight.modules import ocr


def _check(gray, monkeypatch):
    """Compare with the all-pixel rectangle, including ties and rejected tilts."""
    original = gray.copy()
    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    ink = bw == (255 if (bw == 255).mean() < 0.5 else 0)
    ys, xs = np.nonzero(ink)
    all_points = np.column_stack((xs, ys)).astype(np.float32)
    rectangle = cv2.minAreaRect
    seen = []

    def capture(points):
        assert len(points) <= min(len(xs), 2 * len(gray))
        assert points.dtype == np.float32
        result = rectangle(points)
        seen.append(result)
        return result

    monkeypatch.setattr(cv2, "minAreaRect", capture)
    result = ocr._estimate_skew(gray)
    np.testing.assert_array_equal(gray, original)
    if len(xs) < 200:
        assert not seen and result is None
        return
    expected = rectangle(all_points)
    assert seen == [expected]
    angle = expected[-1]
    if angle > 45:
        angle -= 90
    elif angle < -45:
        angle += 90
    assert result == (angle if 2 <= abs(angle) <= 30 else None)


@pytest.mark.parametrize("n", [0, 199, 200, 201, 500, 800])
def test_ink_count_before_row_reduction(n, monkeypatch):
    gray = np.zeros((20, 50), dtype=np.uint8)
    gray.flat[:n] = 255
    _check(gray, monkeypatch)


@pytest.mark.parametrize("shape", [(1, 901), (901, 1), (603, 7), (59, 331)])
def test_sparse_and_dense_masks(shape, monkeypatch):
    rng = np.random.default_rng(6192)
    gray = rng.integers(256, size=shape, dtype=np.uint8)
    _check(gray[:, ::-1], monkeypatch)


@pytest.mark.parametrize("tilt", [-18, 0, 9, 37])
@pytest.mark.parametrize("invert", [False, True])
def test_row_endpoints_with_gaps_and_singletons(tilt, invert, monkeypatch):
    gray = np.zeros((401, 513), np.uint8)
    box = cv2.boxPoints(((256, 200), (321, 122), tilt))
    cv2.fillConvexPoly(gray, np.rint(box).astype(np.int32), 255)
    gray[:, 212:256] = 0
    gray[60, 181] = 255
    _check(255 - gray if invert else gray, monkeypatch)
