"""Recover visible orthogonal connections between outlined boxes.

A rectangular *hole* survives even when a connector joins the outer contours.
Remove those boxes, collect actual contacts and follow each remaining wire.
At a crossing, a component can have four contacts but the pixels don't tell
us which belong together. Never complete a graph by proximity alone.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import NamedTuple

import numpy as np

from ..context import ImageContext, ModuleUnavailable

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

NAME = "diagram"
TITLE = "Diagram geometry"

_INK_THRESHOLD = 160  # preserve antialiased thin lines on light backgrounds
_MIN_SIDE = 18  # avoid small counters inside letters
_MIN_FILL = 0.94  # tolerate slightly rounded corners, reject ellipses
_MAX_BORDER = 12  # a broad dark fill is not a thin frame
_GAP = 3  # subpixel rendering can separate an arrow tip from a border
_MIN_RUN = 9  # need a distinct shaft between contacts or turns
_MAX_WIDTH = 10  # wider ribbons and solid bars are out of scope
_MIN_FLARE = 5  # reject ordinary thickness variation at stroke endings

Point = tuple[int, int]
Box = tuple[int, int, int, int]


class Contact(NamedTuple):
    node: int
    point: Point
    outward: Point


def _border(strip: np.ndarray) -> int:
    """Most normals cross the frame only. Ignore occasional ports or gaps."""
    widths = np.count_nonzero(np.logical_and.accumulate(strip, axis=0), axis=0)
    return int(np.median(widths))


def _boxes(ink: np.ndarray) -> list[Box]:
    contours, hierarchy = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return []
    h, w = ink.shape
    boxes = []
    for contour, (_, _, _, parent) in zip(contours, hierarchy[0]):
        if parent < 0:
            continue
        x, y, a, b = cv2.boundingRect(contour)
        if min(a, b) < _MIN_SIDE:
            continue
        if cv2.contourArea(contour) < _MIN_FILL * (a - 1) * (b - 1):
            continue
        # A hole contour runs on the innermost ink pixel of its frame.
        r, s = x + a - 1, y + b - 1
        # A nearly rectangular loop between boxes can have high area fill
        # but deep intrusions from the blocks at its corners.
        u, v = contour[:, 0].T
        inset = np.minimum(np.minimum(u - x, r - u), np.minimum(v - y, s - v))
        if inset.max() > max(2, 0.08 * min(a, b)):
            continue
        k = _MAX_BORDER + 1
        left = _border(ink[y : s + 1, max(0, x - k + 1) : x + 1][:, ::-1].T)
        right = _border(ink[y : s + 1, r : r + k].T)
        top = _border(ink[max(0, y - k + 1) : y + 1, x : r + 1][::-1])
        bottom = _border(ink[s : s + k, x : r + 1])
        widths = (left, right, top, bottom)
        if 0 < min(widths) and max(widths) <= _MAX_BORDER:
            boxes.append(
                (
                    max(0, x - left + 1),
                    max(0, y - top + 1),
                    min(w, r + right),
                    min(h, s + bottom),
                )
            )
    return sorted(boxes, key=lambda box: (box[1], box[0]))


def _contacts(labels, boxes):
    """Read component IDs just outside each side, retaining separate ports."""
    contacts = defaultdict(list)
    h, w = labels.shape
    for i, (l, t, r, b) in enumerate(boxes):
        for x, y, dx, dy, length in (
            (l - 1, t, -1, 0, b - t),
            (r, t, 1, 0, b - t),
            (l, t - 1, 0, -1, r - l),
            (l, b, 0, 1, r - l),
        ):
            seen = set()
            for gap in range(_GAP + 1):
                u, v = x + gap * dx, y + gap * dy
                if not (0 <= u < w and 0 <= v < h):
                    break
                row = labels[v : v + length, u] if dx else labels[v, u : u + length]
                ids = np.flatnonzero(row)
                if not len(ids):
                    continue
                for group in np.split(ids, np.flatnonzero(np.diff(ids) > 1) + 1):
                    j = int(group[len(group) // 2])
                    label = int(row[j])
                    if label not in seen:
                        p = (u, v + j) if dx else (u + j, v)
                        contacts[label].append(Contact(i, p, (dx, dy)))
                seen.update(row[ids])
    return contacts


def _profile(mask, point, direction):
    """Contiguous center ray and the ink widths normal to it, in travel order."""
    x, y = point
    dx, dy = direction
    view, col, row = (mask, x, y) if dx else (mask.T, y, x)
    step = dx or dy
    view = view[:, col::step]
    gaps = np.flatnonzero(view[row] == 0)
    length = int(gaps[0]) if gaps.size else view.shape[1]
    # Bound the normal scan. A crossing can be as long as the entire image.
    radius = 3 * _MAX_WIDTH
    band = view[max(0, row - radius) : row + radius + 1, :length]
    mid = min(row, radius)
    lo = np.logical_and.accumulate(band[:mid][::-1], axis=0).sum(axis=0)
    hi = np.logical_and.accumulate(band[mid + 1 :], axis=0).sum(axis=0)
    return lo, hi


def _arrow(lo, hi, width):
    """A filled tip widens on both sides before contracting to a shaft.

    A dot, constant-width end cap or transverse tick is insufficient. Limit
    inspection to the endpoint half so an elbow cannot vote for direction.
    """
    n = min(6 * _MAX_WIDTH, len(lo) // 2)
    spans = lo[:n] + hi[:n] + 1
    if n < 5:
        return 0
    # Quantized slopes can repeat the widest span across several pixels.
    peak = n - 1 - int(spans[::-1].argmax())
    widest = int(spans[peak])
    if (
        peak < 3
        # A filled wedge has a sharp shoulder. A round terminal tapers back.
        or spans[min(peak + 3, n - 1)] > max(width + 1, 0.65 * widest)
        or widest < max(2 * width, width + _MIN_FLARE)
        or min(lo[peak], hi[peak]) < 0.28 * widest
        or spans[0] > 0.6 * widest
        or spans[-1] > width + 1
        or not 0.35 * peak <= widest <= 2.2 * peak
        or np.any(np.diff(spans[: peak + 1]) < -1)
        or np.max(np.diff(spans[: peak + 1])) > max(3, widest // 3)
    ):
        return 0
    return peak + 1


def _trace(mask, first, last):
    """Advance to the end of each run, turning only on one-sided continuation.

    Verify all component ink against the recovered route and tip footprints.
    This catches a dangling branch even when it reaches no additional box.
    """
    route = [first.point]
    direction = first.outward
    seen = set()
    covered = np.zeros_like(mask)
    heads = []
    while (route[-1], direction) not in seen:
        point = route[-1]
        seen.add((point, direction))
        x, y = point
        dx, dy = direction
        lo, hi = _profile(mask, point, direction)
        n = len(lo)
        if n < _MIN_RUN:
            return None
        width = int(np.median((lo + hi + 1)[n // 3 : 2 * n // 3]))
        if width > _MAX_WIDTH:
            return None
        # A ray may be one pixel off the shaft center on even-width strokes.
        end = (x + dx * (n - 1), y + dy * (n - 1))
        done = (
            last.outward == (-dx, -dy)
            and max(abs(a - b) for a, b in zip(last.point, end)) <= 1
        )
        if done:
            corner = end
        else:
            # Find the center of the perpendicular stroke at the far end.
            turn = np.flatnonzero(np.maximum(lo, hi) > width + 2)
            if not len(turn) or turn[-1] != n - 1:
                return None
            start = n - 1
            while start > 0 and max(lo[start - 1], hi[start - 1]) > width + 2:
                start -= 1
            if n - start > _MAX_WIDTH or start < _MIN_RUN:
                return None
            j = (start + n - 1) // 2
            if min(lo[j], hi[j]) > width:
                return None
            sign = 1 if hi[j] > lo[j] else -1
            corner = x + dx * j, y + dy * j
            direction = (0, sign) if dx else (sign, 0)
        cv2.line(covered, point, corner, 1, width + 1)
        for contact, a, b, sign in ((first, lo, hi, 1), (last, lo[::-1], hi[::-1], -1)):
            if (sign == 1 and len(route) != 1) or (sign == -1 and not done):
                continue
            depth = _arrow(a, b, width)
            if depth:
                heads.append(contact.node)
                tip = point if sign == 1 else end
                base = tip[0] + sign * dx * depth, tip[1] + sign * dy * depth
                # Concave heads can extend past the contiguous cross-section
                # by a few pixels on either flank.
                cv2.line(covered, tip, base, 1, int(a[depth - 1] + b[depth - 1] + 7))
        route.append(corner)
        if done:
            if np.any(mask > covered):
                return None
            return route, heads
    return None


def run(ctx: ImageContext) -> dict:
    if cv2 is None:
        raise ModuleUnavailable("opencv-python is not installed")
    return _run_gray(ctx.gray)


def _run_gray(gray: np.ndarray, *, scoped: bool = False) -> dict:
    """Trace a raster; when scoped, refuse contacts that reach a crop edge."""
    h, w = gray.shape
    # Choose polarity from the perimeter. Preserve narrow antialiased strokes
    # on a light (or inverted dark) canvas without joining disconnected marks.
    if np.median(np.r_[gray[0], gray[-1], gray[:, 0], gray[:, -1]]) < 128:
        gray = 255 - gray
    ink = (gray < _INK_THRESHOLD).astype(np.uint8)
    boxes = _boxes(ink)
    if scoped:
        # A clipped outline is not a locally observed node. Leave its ink
        # in the residual so it cannot hide additional contacts.
        boxes = [(l, t, r, b) for l, t, r, b in boxes
                 if 0 < l < r < w and 0 < t < b < h]
    nodes = [
        {"id": i, "box": [l / w, t / h, r / w, b / h]}
        for i, (l, t, r, b) in enumerate(boxes)
    ]
    for l, t, r, b in boxes:
        ink[t:b, l:r] = 0
    links = []
    rejected = Counter()
    if len(boxes) >= 2:
        _, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
        for label, ports in _contacts(labels, boxes).items():
            if len(ports) != 2 or ports[0].node == ports[1].node:
                rejected["contact_count"] += 1
                continue
            x, y, a, b, _ = map(int, stats[label])
            if scoped and (x == 0 or y == 0 or x + a == w or y + b == h):
                rejected["crop_boundary"] += 1
                continue
            mask = (labels[y : y + b, x : x + a] == label).astype(np.uint8)
            local = [Contact(i, (u - x, v - y), d) for i, (u, v), d in ports]
            result = _trace(mask, *local)
            if result is None:
                rejected["unsupported_path"] += 1
                continue
            route, heads = result
            links.append(
                {
                    "ends": [p.node for p in ports],
                    "heads": heads,
                    "path": [[(u + x + 0.5) / w, (v + y + 0.5) / h] for u, v in route],
                }
            )
    return {"nodes": nodes, "links": links, "rejected": dict(rejected)}


def render(data: dict) -> list[str]:
    lines = ["Outlined boxes and stroke paths (arrowheads where detected)"]
    for node in data["nodes"]:
        l, t, r, b = node["box"]
        lines.append(f"#{node['id']} at {(l + r) / 2:.1%},{(t + b) / 2:.1%}")
    for link in data["links"]:
        a, b = link["ends"]
        arrow = (
            ("<" if a in link["heads"] else "")
            + "--"
            + (">" if b in link["heads"] else "")
        )
        bends = len(link["path"]) - 2
        shape = "straight" if not bends else ("1 bend" if bends == 1 else f"{bends} bends")
        lines.append(f"#{a} {arrow} #{b} ({shape})")
    if not data["links"]:
        lines.append("No supported links")
    if data["rejected"]:
        lines.append(f"Unresolved contact components: {sum(data['rejected'].values())}")
    return lines
