"""Compare exact OpenCV rectangles and estimator outputs with a 0.7.2 checkout."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from unittest.mock import patch

import cv2
import numpy as np

from blindsight.modules import ocr


def baseline(path):
    spec = importlib.util.spec_from_file_location(
        "blindsight.modules.prior_ocr", Path(path) / "blindsight/modules/ocr.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._estimate_skew


def masks():
    rng = np.random.default_rng(420392)
    for count in (0, 1, 199, 200, 201, 499, 500, 501, 800, 801, 1000):
        a = np.zeros(1000, np.uint8)
        a[:count] = 255
        rng.shuffle(a)
        for h in (1, 10, 100, 1000):
            yield a.reshape(h, -1)
    for i in range(3000):
        h, w = rng.integers(9, 240, 2)
        if i % 3 == 0:
            yield rng.integers(256, size=(h, w), dtype=np.uint8)
        elif i % 3 == 1:
            yield (255 * (rng.random((h, w)) < rng.random())).astype(np.uint8)
        else:
            gray = np.zeros((h, w), np.uint8)
            vertices = rng.integers((0, 0), (w, h), size=(8, 2), dtype=np.int32)
            cv2.fillPoly(gray, [vertices], 255)
            yield gray
    for angle in range(-90, 91):
        for shape in ((80, 80), (160, 20), (210, 1)):
            gray = np.zeros((247, 247), np.uint8)
            box = cv2.boxPoints(((122, 122), shape, angle))
            cv2.fillConvexPoly(gray, np.rint(box).astype(np.int32), 255)
            yield gray
            yield 255 - gray
    # Exercise ties and collinear edges with exact row subsets.
    for i in range(1, 257):
        y, x = np.ogrid[:256, :256]
        yield (255 * ((x + i*y) % 256 < 128)).astype(np.uint8)


def verify(prior):
    rectangle = cv2.minAreaRect
    seen = []

    def capture(points):
        box = rectangle(points)
        seen.append(box)
        return box

    with patch.object(cv2, "minAreaRect", capture):
        accepted = 0
        for n, a in enumerate(masks(), 1):
            seen.clear()
            before = prior(a)
            boxes = seen.copy()
            seen.clear()
            after = ocr._estimate_skew(a)
            assert boxes == seen and before == after, (n, a.shape, boxes, seen, before, after)
            accepted += after is not None
    print(n, "exact rectangle/decision matches,", accepted, "accepted angles")


if __name__ == "__main__":
    verify(baseline(sys.argv[1]))
