"""Bounded exact inventory of actual decoded RGB8 sample colors."""
from __future__ import annotations

from os import PathLike
from typing import Any

import numpy as np

from . import color_regions as _native
from .crop_extraction import validate_crop

DEFAULT_COLOR_LIMIT = 16
MAX_COLOR_LIMIT = 64
_TIE_CHUNK = 65536


def _top_indices(values, counts, limit):
    """Select the top counts, resolving cutoff ties by ascending packed RGB."""
    k = min(limit, len(values))
    if len(values) <= k:
        idx = np.arange(len(values))
    else:
        cutoff = np.partition(counts, -k)[-k]
        hot = np.flatnonzero(counts > cutoff)  # fewer than k by definition
        remaining = k - len(hot)
        parts = [hot]
        # np.unique gives ascending values. Avoid an unbounded array of all
        # equal-count indices on a high-cardinality image.
        start = 0
        while remaining:
            # The K-th threshold guarantees enough ties before exhaustion.
            assert start < len(counts)
            same = np.flatnonzero(counts[start:start+_TIE_CHUNK] == cutoff)
            take = min(remaining, len(same))
            parts.append(same[:take] + start)
            remaining -= take
            start += _TIE_CHUNK
        idx = np.concatenate(parts)
    return idx[np.lexsort((values[idx], -counts[idx]))]


def _inventory(rgb, limit):
    packed = rgb[:, :, 0].astype(np.uint32)
    packed <<= 16
    packed |= rgb[:, :, 1].astype(np.uint32) << 8
    packed |= rgb[:, :, 2].astype(np.uint32)
    values, counts = np.unique(packed, return_counts=True)
    selected = _top_indices(values, counts, limit)
    total = int(packed.size)
    listed = int(counts[selected].sum())
    return {"measured_pixels": total, "distinct_colors": len(values),
            "colors": [{"color": f"#{int(values[i]):06x}", "pixels": int(counts[i])}
                       for i in selected],
            "colors_complete": len(selected) == len(values),
            "listed_fraction": listed / total,
            "omitted_colors": len(values) - len(selected),
            "omitted_pixels": total - listed}


def measure_color_palette(source: str | PathLike[str], *,
                          limit: int = DEFAULT_COLOR_LIMIT,
                          crop: tuple[float, float, float, float] | list[float] | None = None
                          ) -> dict[str, Any]:
    """List up to 64 most frequent actual decoded RGB8 colors and counts.

    The native color-region source, matte and crop policies apply. Colors
    are ordered by descending pixel count, then ascending packed RGB.
    Counts, distinct colors and the omitted tail are measured exactly.
    No inferred background, quantization, clustering, hue or semantic
    color labels. An optional normalized crop may be one pixel wide/high.
    """
    if type(limit) is not int or not 1 <= limit <= MAX_COLOR_LIMIT:
        raise ValueError(f"limit must be an integer from 1 to {MAX_COLOR_LIMIT}")
    if crop is not None:
        crop = validate_crop(crop)
    size, rgb, reason, box = _native._load_native_rgb(
        source, large_crop=crop,
        preflight=lambda w, h: _native._crop_box(crop, w, h) if crop is not None else None)
    base = {"limit": limit, "color_space": "decoded-rgb8", "alpha_canvas": "#ffffff",
            "coordinate_frame": "decoded-image-pixel-edges", "exif_applied": False,
            "image_size": list(size) if size is not None else None}
    if reason is not None:
        return {**base, "status": "abstain", "reason": reason, "colors": [],
                "measured_pixels": None, "distinct_colors": None, "colors_complete": False,
                "listed_fraction": None, "omitted_colors": None, "omitted_pixels": None}
    if box is not None:
        w, h = size
        x0, y0, x1, y1 = box
        rgb = _native._crop_view(rgb, box)
        base["image_size"] = [x1-x0, y1-y0]
        base["coordinate_frame"] = "crop-local-decoded-image-pixel-edges"
        base["region"] = {"original_width": w, "original_height": h, "box_pixels": list(box)}
    return {**base, "status": "measured", **_inventory(rgb, limit)}


def render_color_palette(result: dict[str, Any]) -> str:
    lines = ["=== EXACT COLOR PALETTE ===", f"status: {result['status']}"]
    if result["status"] == "abstain":
        lines.append("reason: " + result["reason"])
        if result["reason"] == "crop_cap":
            lines.append("Choose a smaller region of at most 4,000,000 pixels.")
    else:
        if "region" in result:
            r = result["region"]
            lines.append(f"native source: {r['original_width']}x{r['original_height']}; "
                         f"crop pixels: {r['box_pixels']}")
        w, h = result["image_size"]
        lines.append(f"image: {w}x{h}; {result['measured_pixels']} pixels; "
                     f"{result['distinct_colors']} distinct exact colors")
        for color in result["colors"]:
            lines.append(f"  {color['color']}: {color['pixels']} pixels")
        lines.append(f"listed coverage: {result['listed_fraction']:.2%}; omitted: "
                     f"{result['omitted_colors']} colors, {result['omitted_pixels']} pixels")
    lines.append("Actual decoded RGB8 samples, alpha composited on white. Not perceptual or semantic colors.")
    return "\n".join(lines)
