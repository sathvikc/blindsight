"""Measure nested, independently outlined rectangles without interpreting content.

A bounding box alone does not establish an enclosure: a table cell or the gap
between parallel wires may be rectangular. Require four actual, uninterrupted
directional strokes meeting at the corners. Keep the stroke bounds as witnesses.
"""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

import numpy as np

from ..context import ImageContext, ModuleUnavailable

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

NAME = "containment"
TITLE = "Rectangular enclosures"

# Fixed thresholds cover faint and reversed ink without assuming a page polarity.
# They are not an adaptive contrast or color segmentation algorithm.
_LEVELS = (32, 80, 128, 160, 208, 240)
_MIN_RUN = 19  # suppress small character strokes and counters
_MAX_STROKE = 12  # reject filled rectangles and broad gray regions
_TOLERANCE = 2  # working pixels of threshold/antialiasing edge disagreement
_MAX_SEGMENTS = 512  # skip unusually dense masks instead of quadratic expansion
_MAX_FRAMES = 256  # refuse partial hierarchies when scene complexity exceeds this budget

Box = tuple[int, int, int, int]


def _near(a: Box, b: Box) -> bool:
    return max(abs(x - y) for x, y in zip(a, b)) <= _TOLERANCE


def _segments(ink, horizontal):
    kernel = np.ones((1, _MIN_RUN) if horizontal else (_MIN_RUN, 1), np.uint8)
    opened = cv2.morphologyEx(ink, cv2.MORPH_OPEN, kernel) & ink
    _, _, stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
    segments = []
    for x, y, w, h, pixels in stats[1:]:
        span, thickness = (w, h) if horizontal else (h, w)
        if span >= _MIN_RUN and thickness <= _MAX_STROKE and pixels >= 0.9 * w * h:
            strip = opened[y:y+h, x:x+w]
            if np.any(np.all(strip, axis=1 if horizontal else 0)):
                segments.append(tuple(map(int, (x, y, x + w, y + h))))
    return opened, segments


def _corner(hside, vside, shared):
    l, t = max(hside[0], vside[0]), max(hside[1], vside[1])
    r, b = min(hside[2], vside[2]), min(hside[3], vside[3])
    return l < r and t < b and np.any(shared[t:b, l:r])


def _four_sides(ink):
    horizontal, hs = _segments(ink, True)
    vertical, vs = _segments(ink, False)
    if max(len(hs), len(vs)) > _MAX_SEGMENTS:
        return None
    shared = horizontal & vertical
    # Separate runs must end at the proposed corners. In particular a long
    # grid line must not be cut into invented independent frame perimeters.
    horizontal_index = defaultdict(list)
    vertical_index = defaultdict(list)
    for h in hs:
        horizontal_index[h[0]].append(h)
    for v in vs:
        vertical_index[v[0]].append(v)

    def near_start(index, x):
        for k in range(x - _TOLERANCE, x + _TOLERANCE + 1):
            yield from index[k]

    def aligned(v, top, bottom):
        return (abs(v[1] - top[1]) <= _TOLERANCE
                and abs(v[3] - bottom[3]) <= _TOLERANCE
                and _corner(top, v, shared) and _corner(bottom, v, shared))

    matches = []
    for top in hs:
        for bottom in near_start(horizontal_index, top[0]):
            if bottom[1] - top[3] < _MIN_RUN or abs(bottom[2] - top[2]) > _TOLERANCE:
                continue
            lefts = [v for v in near_start(vertical_index, top[0]) if aligned(v, top, bottom)]
            # The right stroke ends at the horizontal run's right endpoint.
            # Its width may differ, so index from its possible left extents.
            rights = [v for x in range(top[2] - _MAX_STROKE - _TOLERANCE, top[2] + _TOLERANCE)
                      for v in vertical_index[x]
                      if abs(v[2] - top[2]) <= _TOLERANCE and aligned(v, top, bottom)]
            if len(lefts) != 1 or len(rights) != 1:
                continue
            left, right = lefts[0], rights[0]
            interior = (left[2], top[3], right[0], bottom[1])
            if min(interior[2]-interior[0], interior[3]-interior[1]) < _MIN_RUN:
                continue
            sides = (top, right, bottom, left)
            box = (min(s[0] for s in sides), min(s[1] for s in sides),
                   max(s[2] for s in sides), max(s[3] for s in sides))
            matches.append((box, interior, sides))
            if len(matches) > _MAX_FRAMES:
                return None
    return matches


def _inside(a: Box, b: Box) -> bool:
    # Require at least one blank-coordinate separation from the inward side
    # of every witness strip. This is geometric enclosure, not pixel-clear interior.
    return a[0] < b[0] and a[1] < b[1] and a[2] > b[2] and a[3] > b[3]


def run(ctx: ImageContext) -> dict:
    if cv2 is None:
        raise ModuleUnavailable("opencv-python is not installed")
    gray = ctx.gray
    h, w = gray.shape
    clusters = []
    skipped = 0
    seen_counts = set()
    for level in _LEVELS:
        dark = gray < level
        count = np.count_nonzero(dark)
        # Threshold sets are nested; equal counts mean equal masks. Skip
        # duplicates and uniform planes without dropping evidence.
        if count in seen_counts or count in (0, gray.size):
            continue
        seen_counts.add(count)
        for polarity, ink in (("dark", dark), ("light", ~dark)):
            matches = _four_sides(ink.astype(np.uint8))
            if matches is None:
                skipped += 1
                # A missing intermediate enclosure can change immediate
                # parents. Refuse to emit a partial tree under budget pressure.
                return {"scope": "visible rectangular enclosures; not semantic grouping",
                        "frames": [], "ambiguous_parents": [],
                        "overlapping_or_touching": [], "skipped_dense_masks": skipped,
                        "frame_budget_exceeded": True}
            for box, interior, sides in matches:
                witness = (box, interior, sides, level, polarity)
                cluster = next((c for c in clusters if _near(c[0][0], box)), None)
                if cluster is None:
                    clusters.append([witness])
                    if len(clusters) > _MAX_FRAMES:
                        return {"scope": "visible rectangular enclosures; not semantic grouping",
                                "frames": [], "ambiguous_parents": [],
                                "overlapping_or_touching": [], "skipped_dense_masks": skipped,
                                "frame_budget_exceeded": True}
                else:
                    cluster.append(witness)
    # Use an observed, rather than averaged, representative of each repeated
    # geometry. Prefer the medoid so all returned coordinates have real support.
    frames = [min(c, key=lambda a: sum(sum(abs(x-y) for x,y in zip(a[0], b[0]))
                                      for b in c)) for c in clusters]
    frames.sort(key=lambda q: (q[0][1], q[0][0], q[0][3], q[0][2]))
    parents = []
    ambiguous = []
    for i, (box, _, _, _, _) in enumerate(frames):
        viable = [j for j, (_, inner, _, _, _) in enumerate(frames) if j != i and _inside(inner, box)]
        # If two candidate enclosures do not themselves nest, there is no
        # unique immediate parent. Do not silently settle it by area or order.
        nearest = [j for j in viable if not any(j != k and _inside(frames[j][1], frames[k][0])
                                                 for k in viable)]
        if len(nearest) > 1:
            ambiguous.append({"frame": i, "candidates": nearest})
        parents.append(nearest[0] if len(nearest) == 1 else None)

    def normalized(box):
        l,t,r,b = box
        return [l/w,t/h,r/w,b/h]

    conflicts = []
    for (i, a), (j, b) in combinations(enumerate(frames), 2):
        l,t,r,bottom = a[0]
        x,y,u,v = b[0]
        if (max(l,x) <= min(r,u) and max(t,y) <= min(bottom,v)
                and not _inside(a[1], b[0]) and not _inside(b[1], a[0])):
            conflicts.append([i,j])
    return {
        "scope": "visible rectangular enclosures; not semantic grouping",
        "frames": [{"id": i, "box": normalized(box), "inner": normalized(inner),
                    "sides": {name: normalized(s) for name,s in zip(("top","right","bottom","left"),sides)},
                    "threshold": level, "polarity": polarity, "parent": parents[i]}
                   for i,(box,inner,sides,level,polarity) in enumerate(frames)],
        "ambiguous_parents": ambiguous,
        "overlapping_or_touching": conflicts,
        "skipped_dense_masks": skipped,
        "frame_budget_exceeded": False,
    }


def render(data: dict) -> list[str]:
    lines = ["Visible rectangular enclosures, not roles or DOM; no parent means no supported enclosure."]
    for f in data["frames"]:
        l,t,r,b = f["box"]
        parent = f" inside #{f['parent']}" if f["parent"] is not None else ""
        lines.append(f"#{f['id']} [{l:.1%},{t:.1%}–{r:.1%},{b:.1%}]{parent}")
    if not data["frames"]:
        lines.append("No supported frames")
    if data["ambiguous_parents"]:
        lines.append(f"Ambiguous parents: {data['ambiguous_parents']}")
    if data["overlapping_or_touching"]:
        lines.append(f"Overlapping or touching frame pairs: {data['overlapping_or_touching']}")
    if data["frame_budget_exceeded"]:
        lines.append("Frame budget exceeded; no partial hierarchy returned")
    if data["skipped_dense_masks"]:
        lines.append(f"Skipped dense masks: {data['skipped_dense_masks']}")
    return lines
