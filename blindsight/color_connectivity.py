"""Exact native color membership at caller-selected pixel points."""
from __future__ import annotations

from os import PathLike
from typing import Any

import numpy as np

from . import color_regions as _native

MAX_POINTS = 32


def _validate_points(points):
    if not isinstance(points, (list, tuple)) or not 1 <= len(points) <= MAX_POINTS:
        raise ValueError(f"points must contain 1 to {MAX_POINTS} native [x, y] indices")
    normalized = []
    for point in points:
        if (not isinstance(point, (list, tuple)) or len(point) != 2
                or any(type(v) is not int or not 0 <= v < _native._MAX_SIDE for v in point)):
            raise ValueError(f"each point must be two integer indices from 0 to {_native._MAX_SIDE-1}")
        normalized.append(list(point))
    return normalized


def _preflight(points, width, height):
    if any(x >= width or y >= height for x, y in points):
        raise ValueError("point is outside the native image")


def _selected_geometry(labels, groups):
    # Only report components witnessed by selected matching indices.
    # One reusable byte mask, at most MAX_POINTS passes, no per-label
    # statistics allocation for unrelated components.
    scratch = np.empty(labels.shape, np.uint8)
    cv = _native.cv2
    result = []
    for label, group in groups.items():
        # OpenCV scalar compare also rejects a 1x1 label array. NumPy
        # writes the exact 0/1 mask into the same reusable byte buffer.
        np.equal(labels, label, out=scratch)
        # OpenCV 4.8 can omit edge pixels from a uint8-mask boundingRect
        # (upstream #24217). Project nonzero presence onto each axis.
        # Every selected label is present; only O(width + height) scratch.
        xs = np.flatnonzero(scratch.any(axis=0))
        ys = np.flatnonzero(scratch.any(axis=1))
        result.append({"group": group, "matched_pixels": cv.countNonZero(scratch),
                       "box_pixels": [int(xs[0]), int(ys[0]), int(xs[-1])+1, int(ys[-1])+1]})
    return result


def measure_color_connectivity(source: str | PathLike[str], color: str, *,
                               points: list[list[int]] | tuple[tuple[int, int], ...],
                               tolerance: int = 0) -> dict[str, Any]:
    """Group matching native [x, y] seed pixels by eight-connected color.

    The comparison uses the full decoded RGB8 raster and the same color and
    source policy as color regions. At most 32 ordered points, including
    duplicates. Nonmatching points have no group. Group IDs start at 1, in
    first matching seed order, and refer only to this result. Return exact
    counts and boxes for the touched components, not all components or a
    path. No crop, alignment, or semantic identity is inferred.
    """
    color, channels = _native._options(color, tolerance, 1)
    points = _validate_points(points)
    size, rgb, reason, _ = _native._load_native_rgb(
        source, preflight=lambda w, h: _preflight(points, w, h))
    base = {"image_size": list(size) if size is not None else None,
            "coordinate_frame": "decoded-image-pixel-edges",
            "color_space": "decoded-rgb8", "alpha_canvas": "#ffffff",
            "exif_applied": False, "connectivity": 8, "color": color,
            "tolerance": tolerance, "points": points}
    if reason is not None:
        return {**base, "status": "abstain", "reason": reason, "seeds": [], "groups": []}
    mask = _native._color_mask(rgb, channels, tolerance)
    # A nonmatching seed cannot establish a connection even if other
    # foreground pixels exist. Avoid labeling a raster with no matching seed.
    if not any(mask[y, x] for x, y in points):
        return {**base, "status": "measured",
                "seeds": [{"point": point, "matches_color": False, "group": None}
                          for point in points], "groups": []}
    _, labels = _native._label_mask(mask)
    groups = {}
    seeds = []
    for point in points:
        x, y = point
        label = int(labels[y, x])
        if label and label not in groups:
            groups[label] = len(groups) + 1
        seeds.append({"point": point, "matches_color": label != 0, "group": groups.get(label)})
    return {**base, "status": "measured", "seeds": seeds,
            "groups": _selected_geometry(labels, groups)}


def run_connectivity_query(source, query):
    """Validate one shared CLI/MCP object before opening a source."""
    required = {"color", "points"}
    if (type(query) is not dict or required - set(query)
            or set(query) - (required | {"tolerance"})):
        raise ValueError("query must contain color, points and optional tolerance")
    return measure_color_connectivity(source, **query)


def render_color_connectivity(result: dict[str, Any]) -> str:
    lines = ["=== COLOR CONNECTIVITY ===",
             f"color: {result['color']}; maximum channel difference: {result['tolerance']}",
             f"status: {result['status']}"]
    if result["status"] == "abstain":
        lines.append("reason: " + result["reason"])
    else:
        w, h = result["image_size"]
        lines.append(f"native image: {w}x{h}; eight-neighbor connectivity")
        for seed in result["seeds"]:
            detail = f"group {seed['group']}" if seed["matches_color"] else "does not match"
            lines.append(f"  point {seed['point']}: {detail}")
        for group in result["groups"]:
            lines.append(f"  group {group['group']}: {group['matched_pixels']} pixels, "
                         f"box {group['box_pixels']}")
    lines.append("Decoded RGB8 on white. Native pixel adjacency only; not a physical or semantic connection.")
    return "\n".join(lines)
