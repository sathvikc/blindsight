"""Rejected experiment: exact histogram median for deskew canvas. Not runtime."""
from __future__ import annotations

from typing import Callable
import cv2
import numpy as np
from PIL import Image

PointMapper = Callable[[float, float], tuple[float, float]]


def _median_luminance(gray: np.ndarray) -> int:
    """Integer median of a nonempty uint8 grayscale raster.

    A histogram needs only 256 bins rather than a full raster-sized copy
    for NumPy's partition. Both central ranks matter for even-sized inputs;
    averaging them with integer division matches int(np.median(gray)).
    """
    if gray.dtype != np.uint8 or gray.ndim != 2 or not gray.size:
        return int(np.median(gray))
    lower, upper = (gray.size - 1) // 2, gray.size // 2
    cumulative = 0
    low = None
    for value, count in enumerate(Image.fromarray(gray).histogram()):
        cumulative += count
        if low is None and cumulative > lower:
            low = value
        if cumulative > upper:
            return (low + value) // 2
    raise AssertionError("grayscale histogram did not cover the raster")


def _deskew_pass(gray: np.ndarray,
                 angle: float) -> tuple[Image.Image, PointMapper]:
    """Rotate the page level, expanding the canvas so no text is cropped."""
    h, w = gray.shape
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    cos, sin = abs(matrix[0, 0]), abs(matrix[0, 1])
    new_w = int(h * sin + w * cos)
    new_h = int(h * cos + w * sin)
    matrix[0, 2] += new_w / 2 - w / 2
    matrix[1, 2] += new_h / 2 - h / 2
    # Fill the exposed corners with the median luminance (≈ page background)
    # so they don't read as huge dark shapes.
    bg = _median_luminance(gray)
    rotated = cv2.warpAffine(gray, matrix, (new_w, new_h),
                             flags=cv2.INTER_CUBIC, borderValue=bg)
    inverse = cv2.invertAffineTransform(matrix)

    def mapper(x: float, y: float) -> tuple[float, float]:
        return (inverse[0, 0] * x + inverse[0, 1] * y + inverse[0, 2],
                inverse[1, 0] * x + inverse[1, 1] * y + inverse[1, 2])

    return Image.fromarray(rotated), mapper
