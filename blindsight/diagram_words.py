"""Compose measured OCR word rectangles and observed graph bounds.

No extraction, recognition or semantic naming occurs here.
"""
from __future__ import annotations

import math
from typing import Any
from .descriptor import _diagram_links

# Node fractions may have been rounded. Leave a strict margin and reject
# contact with a competing box. Bound work even for caller-created descriptors.
_MARGIN = .001
_MAX_PAIRS = 250_000
_MAX_WORDS = 2_000
_MALFORMED = "malformed diagram word evidence"


def _number(value: Any) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _box(value: Any) -> tuple[float, float, float, float]:
    if (not isinstance(value, list) or len(value) != 4
            or not all(_number(v) for v in value)):
        raise ValueError(_MALFORMED)
    l, t, r, b = value
    if not l < r or not t < b:
        raise ValueError(_MALFORMED)
    return l, t, r, b


def _within(box) -> bool:
    return all(0 <= v <= 1 for v in box)


def _extent(record: Any):
    if (not isinstance(record, dict) or not isinstance(record.get("text"), str)
            or not record["text"] or type(record.get("within_image")) is not bool):
        raise ValueError(_MALFORMED)
    if "quad" not in record or "bbox" not in record:
        raise ValueError(_MALFORMED)
    quad, bbox = record["quad"], record["bbox"]
    if quad is None and bbox is None and not record["within_image"]:
        return None
    if (not isinstance(quad, list) or len(quad) != 4
            or any(not isinstance(p, list) or len(p) != 2
                   or not all(_number(v) for v in p) for p in quad)):
        raise ValueError(_MALFORMED)
    box = _box(bbox)
    xs, ys = zip(*quad)
    # Native positive engine rectangles transformed by an affine map are
    # strictly convex. A collapsed or self-crossing caller quad is invalid.
    turns = []
    try:
        for i in range(4):
            a, b, c = quad[i], quad[(i+1)%4], quad[(i+2)%4]
            turns.append((b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0]))
    except OverflowError as exc:
        raise ValueError(_MALFORMED) from exc
    if not (all(t > 0 and _number(t) for t in turns)
            or all(t < 0 and _number(t) for t in turns)):
        raise ValueError(_MALFORMED)
    if box != (min(xs), min(ys), max(xs), max(ys)) or record["within_image"] != _within(box):
        raise ValueError(_MALFORMED)
    return box


def _associate(box, boxes):
    if box is None:
        return "no_extent", []
    if not _within(box):
        return "outside_image", []
    l, t, r, b = box
    possible, inside = [], []
    for j, (x, y, X, Y) in enumerate(boxes):
        if l <= X + _MARGIN and r >= x - _MARGIN and t <= Y + _MARGIN and b >= y - _MARGIN:
            possible.append(j)
            if x + _MARGIN < l and y + _MARGIN < t and r < X - _MARGIN and b < Y - _MARGIN:
                inside.append(j)
    if len(inside) == len(possible) == 1:
        return "inside", inside
    return ("ambiguous" if possible else "outside"), possible


def evidence(graph: dict, ocr: dict, frames: list[int]) -> dict | None:
    """Return indexed evidence; no allocation beyond the existing word cap."""
    count, _ = _diagram_links(graph)
    boxes = [_box(node.get("box")) for node in graph["nodes"]]
    if not all(_within(b) for b in boxes):
        raise ValueError(_MALFORMED)
    if not isinstance(ocr, dict):
        raise ValueError(_MALFORMED)
    words = ocr.get("word_extents")
    if words is None and "word_extents" not in ocr:
        return None  # Original OCR without opt-in.
    total, truncated = ocr.get("word_count"), ocr.get("word_boxes_truncated")
    reported_count = ocr.get("word_boxes_count")
    if (not isinstance(words, list) or len(words) > _MAX_WORDS
            or type(total) is not int or total < len(words)
            or type(truncated) is not bool or truncated != (total > len(words))
            or type(reported_count) is not int or reported_count != len(words)):
        raise ValueError(_MALFORMED)
    if count * len(words) > _MAX_PAIRS:
        return {"frames": frames, "truncated": truncated, "budget_exceeded": True,
                "words": [], "groups": []}
    records, groups = [], []
    for i, word in enumerate(words):
        status, candidates = _associate(_extent(word), boxes)
        records.append({"word": i, "text": word["text"], "status": status,
                        "candidates": candidates})
        if status != "inside":
            continue
        node = candidates[0]
        # Keep only consecutive entries in the selected engine pass. Separate
        # groups on the same node remain separate, never reordered or joined.
        if groups and groups[-1]["node"] == node and groups[-1]["indices"][-1] == i - 1:
            group = groups[-1]
        else:
            group = {"node": node, "indices": [], "words": []}
            groups.append(group)
        group["indices"].append(i)
        group["words"].append(word["text"])
    return {"frames": frames, "truncated": truncated, "budget_exceeded": False,
            "words": records, "groups": groups}


def tokens(value: Any) -> tuple[str, ...]:
    if (not isinstance(value, (list, tuple)) or not value
            or len(value) > _MAX_WORDS or any(not isinstance(v, str) or not v for v in value)):
        raise ValueError("expected a nonempty sequence of observed OCR words")
    return tuple(value)


def unique_node(info: dict, wanted: tuple[str, ...]) -> int | None:
    # Uniqueness is among definite groups, not semantic labels. Report
    # ambiguous words separately; never include them in a group or match.
    if info["truncated"] or info["budget_exceeded"] or any(
            r["status"] in ("no_extent", "outside_image") for r in info["words"]):
        return None
    hits = [g["node"] for g in info["groups"] if tuple(g["words"]) == wanted]
    if len(hits) != 1:
        return None
    node = hits[0]
    if sum(g["node"] == node for g in info["groups"]) != 1:
        return None
    return node
