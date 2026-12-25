"""Experimental local RGB shifts for a caller-supplied common raster grid."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

from blindsight.animation import animation_abstention_reason
from blindsight.context import has_alpha_data, load_visual_source, visual_rgba
from blindsight.image_occurrences import _local_file

_TILE = 8
_CLIP = 16  # one quarter extreme samples cannot alone cross 5
_MIN_SHIFT = 5
_MIN_COS = .80
_MAX_REGIONS = 32


def _abstain(reason):
    return {"status": "abstain", "reason": reason, "regions": []}


def _vectors(diff):
    # Bound each pixel's leverage before pooling. Include partial edge tiles.
    h, w = diff.shape[:2]
    y, x = np.arange(0, h, _TILE), np.arange(0, w, _TILE)
    counts = np.outer(np.diff(np.append(y, h)), np.diff(np.append(x, w)))
    rows = np.add.reduceat(diff.clip(-_CLIP, _CLIP), x, axis=1, dtype=np.int32)
    sums = np.add.reduceat(rows, y, axis=0, dtype=np.int32)
    return sums / counts[:, :, None], counts


def _connected(a, b):
    # Direction survives moderate changes in strength and dominant channel.
    return ((a * b).sum(axis=-1) >= _MIN_COS *
            np.sqrt((a * a).sum(axis=-1) * (b * b).sum(axis=-1)))


def _groups(vectors, counts, active):
    # Four-neighbor flood fill, joining only similarly directed vectors.
    down = _connected(vectors[:-1], vectors[1:])
    right = _connected(vectors[:, :-1], vectors[:, 1:])
    h, w = active.shape
    for y, x in zip(*active.nonzero()):
        if not active[y, x]:
            continue
        active[y, x] = False
        stack = [(int(y), int(x))]
        left = rightmost = int(x)
        top = bottom = int(y)
        area = 0
        while stack:
            j, i = stack.pop()
            left, rightmost = min(left, i), max(rightmost, i)
            top, bottom = min(top, j), max(bottom, j)
            area += int(counts[j, i])
            for v, u, linked in ((j - 1, i, j and down[j - 1, i]),
                                 (j, i - 1, i and right[j, i - 1]),
                                 (j + 1, i, j + 1 < h and down[j, i]),
                                 (j, i + 1, i + 1 < w and right[j, i])):
                if linked and active[v, u]:
                    active[v, u] = False
                    stack.append((v, u))
        yield area, (left, top, rightmost + 1, bottom + 1)


def _regions(diff):
    h, w = diff.shape[:2]
    vectors, counts = _vectors(diff)
    active = np.abs(vectors).max(axis=-1) >= _MIN_SHIFT
    if counts[active].sum() > .20 * h * w:
        return _abstain("widespread_difference")
    minimum = max(256, math.ceil(.0015 * h * w))
    groups = []
    for area, (left, top, right, bottom) in _groups(vectors, counts, active):
        box = (left * _TILE, top * _TILE, min(right * _TILE, w), min(bottom * _TILE, h))
        # Require two full tile widths in both directions. Partial border
        # rows and isolated stripes cannot establish a patch.
        if area >= minimum and min(box[2] - box[0], box[3] - box[1]) >= 2 * _TILE:
            groups.append((-area, box))
    groups.sort()
    regions = []
    for neg_area, (x, y, end_x, end_y) in groups[:_MAX_REGIONS]:
        region = diff[y:end_y, x:end_x]
        regions.append({"box": [x, y, end_x, end_y], "support": -neg_area,
                        "mean": region.mean((0, 1)).round(5).tolist()})
    return {"status": "measured", "regions": regions, "count": len(groups),
            "truncated": len(groups) > _MAX_REGIONS}


def measure(query, reference):
    paths = [_local_file(path) for path in (query, reference)]
    with Image.open(paths[0]) as q, Image.open(paths[1]) as r:
        w, h = q.size
        if q.size != r.size:
            return _abstain("size_mismatch")
        if max(w, h) > 2048 or min(w, h) < 32 or w * h > 2073600:
            return _abstain("input_cap")
        arrays = []
        for im in (q, r):
            if im.format not in ("PNG", "JPEG"):
                return _abstain("unsupported_format")
            reason = animation_abstention_reason(im)
            if reason:
                return _abstain(reason)
            key = load_visual_source(im)
            if has_alpha_data(im) and visual_rgba(im, key).getchannel("A").getextrema() != (255, 255):
                return _abstain("nonopaque_image")
            arrays.append(np.asarray(im.convert("RGB")))
        return _regions(np.subtract(*arrays, dtype=np.int16))
