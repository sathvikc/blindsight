"""Measure caller-selected color runs in native decoded pixel strips."""
from __future__ import annotations

from os import PathLike
from typing import Any

import numpy as np

from .color_regions import _MAX_SIDE, _color_mask, _load_native_rgb, _options

MAX_STRIPS = 32
MAX_RUNS_PER_STRIP = 128
_AXES = ("rows", "columns")


def _sequence(value):
    return isinstance(value, (list, tuple))


def _validate_geometry(axis, positions, span):
    if axis not in _AXES:
        raise ValueError("axis must be rows or columns")
    if not _sequence(positions) or not 1 <= len(positions) <= MAX_STRIPS:
        raise ValueError(f"positions must contain 1 to {MAX_STRIPS} native pixel indices")
    if any(type(i) is not int or not 0 <= i < _MAX_SIDE for i in positions):
        raise ValueError(f"positions must be integer indices from 0 to {_MAX_SIDE-1}")
    if span is not None and (
        not _sequence(span) or len(span) != 2
        or any(type(v) is not int for v in span)
        or not 0 <= span[0] < span[1] <= _MAX_SIDE
    ):
        raise ValueError(f"span must be two integer edges 0 <= start < end <= {_MAX_SIDE}")
    return list(positions), list(span) if span is not None else None


def _resolve_geometry(axis, positions, span, width, height):
    across, along = (height, width) if axis == "rows" else (width, height)
    if max(positions) >= across:
        raise ValueError("position is outside the native image")
    resolved = span if span is not None else [0, along]
    if resolved[1] > along:
        raise ValueError("span is outside the native image")
    return resolved


def _strip_runs(mask, index, start):
    bits = mask.ravel() != 0
    edges = np.flatnonzero(np.diff(np.r_[False, bits, False])) + start
    count = len(edges) // 2
    complete = count <= MAX_RUNS_PER_STRIP
    return {"index": index, "matched_pixels": int(np.count_nonzero(bits)),
            "run_count": count, "runs_complete": complete,
            "runs": edges.reshape(-1, 2).tolist() if complete else []}


def measure_color_runs(source: str | PathLike[str], color: str, *, axis: str,
                       positions: list[int] | tuple[int, ...],
                       span: list[int] | tuple[int, int] | None = None,
                       tolerance: int = 0) -> dict[str, Any]:
    """Measure matching pixel intervals on up to 32 rows or columns.

    Indices and half-open interval edges are native decoded pixels. A row
    scans x coordinates, a column scans y coordinates. Duplicate positions
    are retained in order. Omit span to scan each entire strip. Uses the
    same RGB8 color equality, alpha matte and source caps as color regions.
    Every strip reports exact counts; if it has more than 128 runs, all
    interval geometry for that strip is withheld. Nothing is inferred
    between strips.
    """
    color, channels = _options(color, tolerance, 1)
    positions, span = _validate_geometry(axis, positions, span)
    size, rgb, reason, resolved = _load_native_rgb(
        source, preflight=lambda w, h: _resolve_geometry(axis, positions, span, w, h))
    base = {"image_size": list(size) if size is not None else None,
            "coordinate_frame": "decoded-image-pixel-edges",
            "color_space": "decoded-rgb8", "alpha_canvas": "#ffffff",
            "exif_applied": False, "color": color, "tolerance": tolerance,
            "axis": axis, "positions": positions, "span": span}
    if reason is not None:
        return {**base, "status": "abstain", "reason": reason, "strips": []}
    start, end = resolved
    strips = []
    for index in positions:
        stripe = rgb[index:index+1, start:end] if axis == "rows" else rgb[start:end, index:index+1]
        strips.append(_strip_runs(_color_mask(stripe, channels, tolerance), index, start))
    return {**base, "span": resolved, "status": "measured", "strips": strips}


def run_color_query(source, query):
    """Validate the shared CLI/MCP object before touching the image."""
    required = {"color", "axis", "positions"}
    if (type(query) is not dict or required - set(query)
            or set(query) - (required | {"span", "tolerance"})):
        raise ValueError("query must contain color, axis, positions and optional span, tolerance")
    if "span" in query and query["span"] is None:
        raise ValueError("omit span to scan the full strip")
    return measure_color_runs(source, **query)


def render_color_runs(result: dict[str, Any]) -> str:
    lines = ["=== COLOR RUNS ===",
             f"color: {result['color']}; maximum channel difference: {result['tolerance']}",
             f"status: {result['status']}"]
    if result["status"] == "abstain":
        lines.append("reason: " + result["reason"])
    else:
        w, h = result["image_size"]
        lines.append(f"native image: {w}x{h}; {result['axis']}; span: {result['span']}")
        for strip in result["strips"]:
            detail = str(strip["runs"]) if strip["runs_complete"] else "intervals withheld (limit 128)"
            lines.append(f"  index {strip['index']}: {strip['matched_pixels']} pixels, "
                         f"{strip['run_count']} runs; {detail}")
    lines.append("Native half-open pixel intervals; decoded RGB8 on white. No inference between strips.")
    return "\n".join(lines)
