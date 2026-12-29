"""Colour analysis: dominant palette, up to 3x3 colour grid, grayscale detection.

Dominant colours come from Pillow's built-in median-cut quantiser rather than an
extra dependency. Every colour is reported with both a hex code and a
human-readable name, since the name is what an LLM reasons with most reliably.
"""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from PIL import Image

from ..colornames import accent_name, nearest_name, to_hex
from ..context import ImageContext

NAME = "colors"
TITLE = "Colors"

_MAX_PALETTE = 8
_MIN_COVERAGE = 0.04  # drop colours covering < 4% of the image
_ACCENT_MIN_COVERAGE = 0.004  # an accent must still cover > 0.4% to be real
_ACCENT_MIN_CHROMA = 45  # max-min channel spread; below this it is ~neutral


def _is_grayscale(rgb: np.ndarray) -> bool:
    # Largest per-pixel spread between channels; tiny spread => effectively gray.
    # ImageContext guarantees three uint8 channels. Comparing channels
    # elementwise avoids two generic reductions over a length-three axis.
    # The subtraction cannot underflow: every maximum is >= its minimum.
    r, g, b = np.moveaxis(rgb, -1, 0)
    highest = np.maximum(np.maximum(r, g), b)
    lowest = np.minimum(np.minimum(r, g), b)
    spread = highest - lowest
    return float(spread.mean()) < 10.0


def _palette_bins(pil: Image.Image) -> list[tuple[tuple[int, int, int], float]]:
    """Quantise once and return [(rgb, coverage), ...] for every palette bin."""
    small = pil.convert("RGB")
    small.thumbnail((200, 200), Image.LANCZOS)
    quantized = small.quantize(colors=_MAX_PALETTE, method=Image.MEDIANCUT)

    palette = quantized.getpalette() or []
    counts = np.bincount(
        np.asarray(quantized, dtype=np.int64).ravel(),
        minlength=_MAX_PALETTE,
    )
    total = counts.sum() or 1

    bins: list[tuple[tuple[int, int, int], float]] = []
    for index, count in enumerate(counts):
        if count == 0:
            continue
        rgb = tuple(int(c) for c in palette[index * 3 : index * 3 + 3])
        if len(rgb) != 3:
            continue
        bins.append((rgb, count / total))
    return bins


def _dominant_colors(bins: list[tuple[tuple[int, int, int], float]]) -> list[dict[str, Any]]:
    colors: list[dict[str, Any]] = []
    for rgb, coverage in bins:
        if coverage < _MIN_COVERAGE:
            continue
        colors.append({
            "hex": to_hex(rgb),
            "name": nearest_name(rgb),
            "coverage": round(float(coverage), 3),
        })
    colors.sort(key=lambda c: c["coverage"], reverse=True)
    return colors[:5]


def _accent_colors(
    bins: list[tuple[tuple[int, int, int], float]],
    dominant: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Chromatic colours that fall *below* the dominant floor.

    A brand colour that owns little area (an amber logo mark on white, a thin
    cyan rule) never reaches the dominant list, yet "what colour is this?" often
    hinges on it. We surface such colours separately, ranked by area, skipping
    any whose hue is already represented among the dominant colours.
    """
    dominant_names = {c["name"] for c in dominant}
    accents: list[dict[str, Any]] = []
    for rgb, coverage in bins:
        if coverage >= _MIN_COVERAGE or coverage < _ACCENT_MIN_COVERAGE:
            continue
        if (max(rgb) - min(rgb)) < _ACCENT_MIN_CHROMA:
            continue  # effectively neutral, not a colour accent
        if nearest_name(rgb) in dominant_names:
            continue  # already covered by a dominant colour of the same hue
        accents.append({
            "hex": to_hex(rgb),
            "name": accent_name(rgb),
            "coverage": round(float(coverage), 3),
        })
    accents.sort(key=lambda c: c["coverage"], reverse=True)
    return accents[:2]


def _cell_dominant(cell: np.ndarray) -> tuple[int, int, int]:
    """Estimate the dominant color in a cell from its largest bucket.

    Averaging an entire cell can blend distinct colors. Instead bucket the
    pixels coarsely, take the fullest bucket and average its pixels. The
    representative average need not be an exact sample present in the cell.
    """
    # Eight equal bins per RGB channel preserve the old 9-bit bucket
    # ordering and argmax tie rule. The bounded 1600px working raster
    # keeps every count exactly representable in the float32 histogram.
    hist = cv2.calcHist([cell], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3)
    top = int(hist.argmax())
    count = int(hist.flat[top])
    low = ((top >> 6) * 32, ((top >> 3) & 7) * 32, (top & 7) * 32)
    high = tuple(value + 31 for value in low)
    mask = cv2.inRange(cell, low, high)
    # Sum original uint8 samples, not bucket centers. Exact integer
    # division gives the same floor of the previous channel-wise mean.
    sums = cv2.sumElems(cv2.bitwise_and(cell, cell, mask=mask))
    return tuple(int(value) // count for value in sums[:3])


def _grid(rgb: np.ndarray) -> list[list[dict[str, str]]]:
    h, w = rgb.shape[:2]
    # Split only as many times as there are working pixels on each axis.
    # This retains the original thirds on normal images, without empty cells
    # or duplicated pixels on tiny images (including downscaled thin strips).
    rows, columns = min(3, h), min(3, w)
    ys = np.linspace(0, h, rows + 1, dtype=int)
    xs = np.linspace(0, w, columns + 1, dtype=int)
    grid: list[list[dict[str, str]]] = []
    for r in range(rows):
        row: list[dict[str, str]] = []
        for c in range(columns):
            cell = rgb[ys[r]:ys[r + 1], xs[c]:xs[c + 1]]
            dom_rgb = _cell_dominant(cell)
            row.append({"hex": to_hex(dom_rgb), "name": nearest_name(dom_rgb)})
        grid.append(row)
    return grid


def run(ctx: ImageContext) -> dict[str, Any]:
    bins = _palette_bins(ctx.visual_pil)
    dominant = _dominant_colors(bins)
    return {
        "dominant": dominant,
        "accent": _accent_colors(bins, dominant),
        "grid": _grid(ctx.rgb),
        "grayscale": _is_grayscale(ctx.rgb),
    }


def render(data: dict[str, Any]) -> list[str]:
    lines: list[str] = []

    dominant = data["dominant"]
    if dominant:
        parts = [f"{c['name']} {c['hex']} ({int(c['coverage'] * 100)}%)"
                 for c in dominant]
        lines.append("dominant: " + ", ".join(parts))

    accent = data.get("accent") or []
    if accent:
        def _pct(cov: float) -> str:
            return f"{int(cov * 100)}%" if cov >= 0.01 else "<1%"
        parts = [f"{c['name']} {c['hex']} ({_pct(c['coverage'])})"
                 for c in accent]
        lines.append("accent: " + ", ".join(parts))

    grid = data["grid"]
    rows, columns = len(grid), len(grid[0])
    lines.append("grid:" if rows == columns == 3
                 else f"grid ({rows}x{columns}, rows x columns):")
    row_labels = {1: ("",), 2: ("T", "B"), 3: ("T", "M", "B")}[rows]
    col_labels = {1: ("",), 2: ("L", "R"), 3: ("L", "C", "R")}[columns]
    for row_label, row in zip(row_labels, grid):
        cells = "  ".join(
            f"{row_label + col_label or 'ALL'}:{cell['name']}"
            for col_label, cell in zip(col_labels, row)
        )
        lines.append(f"  {cells}")

    lines.append(f"grayscale: {str(data['grayscale']).lower()}")
    return lines
