"""Opt-in same-scale raster patch search with full-pixel appearance witnesses."""

from __future__ import annotations

from contextlib import ExitStack
from os import PathLike
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .context import (check_image_size, load_visual_source, png_sample_fields,
                      reject_unverified_encoded_source, visual_rgba)
from .animation import animation_abstention_reason
from .color_regions import _MAX_SOURCE_BYTES, _native_rgb8_sample_reason
from .pixel_changes import _opaque_rgb

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

_MIN_SIDE = 8
_MAX_QUERY_SIDE = 256
_MAX_REFERENCE_SIDE = 4096
_MAX_REFERENCE_PIXELS = 8_000_000
_MAX_PROPOSALS = 1024
_MAX_RESULTS = 128
_CORRELATION = .93
_MAX_MEAN_ERROR = 6
_MAX_CHANGED_FRACTION = .01
_CHANGED_CHANNEL_ERROR = 35
_MAX_TILE_ERROR = 10

MATCH_MODES = ("appearance", "exact")
_EXACT_METHOD = "native_rgb8_exact_window"
_EXACT_FULL_CHECK_CAP = 8192
_EXACT_PIXEL_BUDGET = 16_000_000


def _textured(query: np.ndarray) -> bool:
    signed = query.astype(np.int16)
    transitions = sum(int(np.count_nonzero(
        np.max(np.abs(np.diff(signed, axis=axis)), axis=2) >= 16))
        for axis in (0, 1))
    return float(query.reshape(-1, 3).std(axis=0).max()) >= 8 and transitions >= 8


def _local_peaks(score: np.ndarray) -> tuple[list[tuple[int, int, float]] | None, int]:
    keep = (np.isfinite(score) & (score >= _CORRELATION)
            & (score == cv2.dilate(score, np.ones((3, 3), np.uint8))))
    count = int(keep.sum())
    if count > _MAX_PROPOSALS:
        return None, count
    ys, xs = np.nonzero(keep)
    return [(int(x), int(y), float(score[y, x])) for x, y in zip(xs, ys)], count


def _overlaps(a: list[int], b: list[int]) -> bool:
    return (min(a[2], b[2]) > max(a[0], b[0])
            and min(a[3], b[3]) > max(a[1], b[1]))


def _abstain(reason: str, proposals: int = 0) -> dict[str, Any]:
    return {"status": "abstain", "reason": reason, "matches": [],
            "proposal_count": proposals}


def _search_rgb(query: np.ndarray, reference: np.ndarray) -> dict[str, Any]:
    h, w = query.shape[:2]
    rh, rw = reference.shape[:2]
    if h > rh or w > rw:
        return {"status": "no_match", "matches": [], "proposal_count": 0}
    if not _textured(query):
        return _abstain("low_texture")

    # Search all integer offsets without scaling. Only local maxima that
    # pass correlation enter independent full-color pixel verification.
    score = cv2.matchTemplate(reference, query, cv2.TM_CCOEFF_NORMED)
    peaks, count = _local_peaks(score)
    if peaks is None:
        return _abstain("proposal_cap", count)

    signed = query.astype(np.int16)
    verified = []
    for x, y, correlation in peaks:
        error = np.abs(signed - reference[y:y+h, x:x+w].astype(np.int16))
        mean = float(error.mean())
        changed = float((error.max(axis=2) > _CHANGED_CHANNEL_ERROR).mean())
        if mean > _MAX_MEAN_ERROR or changed > _MAX_CHANGED_FRACTION:
            continue
        worst = max(float(tile.mean())
                    for row in np.array_split(error, 4, axis=0)
                    for tile in np.array_split(row, 4, axis=1))
        if worst > _MAX_TILE_ERROR:
            continue
        verified.append({
            "box_pixels": [x, y, x+w, y+h],
            "correlation": correlation,
            "mean_rgb_error": mean,
            "fraction_max_channel_error_gt35": changed,
            "worst_tile_mean_rgb_error": worst,
        })

    distinct: list[dict[str, Any]] = []
    for match in sorted(verified, key=lambda m: (
            m["mean_rgb_error"], -m["correlation"],
            m["box_pixels"][1], m["box_pixels"][0])):
        x, y = match["box_pixels"][:2]
        # Nearby maxima can describe the same placement. Collapse <=2px
        # jitter, but never resolve genuine remaining overlap by guessing.
        if any(abs(x - m["box_pixels"][0]) <= 2
               and abs(y - m["box_pixels"][1]) <= 2 for m in distinct):
            continue
        if any(_overlaps(match["box_pixels"], m["box_pixels"]) for m in distinct):
            return _abstain("ambiguous_overlap", count)
        distinct.append(match)
        if len(distinct) > _MAX_RESULTS:
            return _abstain("result_cap", count)

    matches = sorted(distinct, key=lambda m: (m["box_pixels"][1], m["box_pixels"][0]))
    for match in matches:
        x0, y0, x1, y1 = match["box_pixels"]
        match["reference_bbox"] = [x0/rw, y0/rh, x1/rw, y1/rh]
    return {"status": "matches" if matches else "no_match",
            "matches": matches, "proposal_count": count}


def _local_file(path: str | PathLike[str]) -> Path:
    file = Path(path)
    if not file.is_file():
        if not file.exists():
            raise FileNotFoundError(file)
        raise ValueError("image must be an existing regular local file")
    return file


def _opaque(image: Image.Image) -> bool:
    if image.format == "PNG" and image.mode in ("1", "L"):
        depth, color_type = png_sample_fields(image, purpose="transparency")
        if color_type == 0 and depth in (1, 2, 4):
            # Pillow expands low-bit grayscale samples, but its generic RGBA
            # conversion can compare them to the unexpanded transparency key.
            # Validate the original key before decoding, including late tRNS.
            gray_key = load_visual_source(image)
            return (gray_key is None
                    or visual_rgba(image, gray_key).getchannel("A").getextrema() == (255, 255))
    if "A" not in image.getbands() and "a" not in image.getbands() and "transparency" not in image.info:
        return True
    return image.convert("RGBA").getchannel("A").getextrema() == (255, 255)


def _exact_result(count, boxes, checks=0, pixels=0, *, incomplete=False):
    result = {"status": "incomplete" if incomplete else "complete",
              "matches": [{"box_pixels": box} for box in boxes],
              "preview_truncated": count > len(boxes),
              "full_checks": checks, "checked_pixels": pixels}
    if incomplete:
        return {**result, "reason": "work_cap", "verified_count_lower_bound": count}
    return {**result, "count": count}


def _constant_exact(query, reference):
    """Exact count without allocating coordinates for every equal window."""
    h, w = query.shape[:2]
    rh, rw = reference.shape[:2]
    color = tuple(map(int, query[0, 0]))
    unequal = (cv2.inRange(reference, color, color) == 0).astype(np.uint8)
    # Each integral entry is at most the admitted 8M source pixels.
    integral = cv2.integral(unequal, sdepth=cv2.CV_32S)
    count = 0
    boxes = []
    for y in range(rh-h+1):
        equal = (integral[y+h, w:] - integral[y, w:]
                 - integral[y+h, :-w] + integral[y, :-w]) == 0
        count += int(np.count_nonzero(equal))
        if len(boxes) < _MAX_RESULTS:
            boxes.extend([int(x), y, int(x+w), y+h]
                         for x in np.flatnonzero(equal)[:_MAX_RESULTS-len(boxes)])
    return _exact_result(count, boxes)


def _exact_search(query, reference):
    h, w = query.shape[:2]
    rh, rw = reference.shape[:2]
    oh, ow = rh-h+1, rw-w+1
    if oh <= 0 or ow <= 0:
        return _exact_result(0, [])
    if np.all(query == query[0, 0]):
        return _constant_exact(query, reference)

    # An exact window must match every anchor. Nine grid positions and up
    # to four rare query colors are only filters, not proof of equality.
    anchors = [(y, x) for y in (0, h//2, h-1) for x in (0, w//2, w-1)]
    colors, counts = np.unique(query.reshape(-1, 3), axis=0, return_counts=True)
    for i in np.argsort(counts, kind="stable")[:4]:
        y, x = np.argwhere(np.all(query == colors[i], axis=2))[0]
        anchors.append((int(y), int(x)))
    keep = np.ones((oh, ow), bool)
    for y, x in dict.fromkeys(anchors):
        color = tuple(map(int, query[y, x]))
        keep &= cv2.inRange(reference[y:y+oh, x:x+ow], color, color) != 0
        if not keep.any():
            return _exact_result(0, [])

    count = checks = pixels = 0
    boxes = []
    for y in range(oh):
        for x in np.flatnonzero(keep[y]):
            if checks >= _EXACT_FULL_CHECK_CAP or pixels + h*w > _EXACT_PIXEL_BUDGET:
                return _exact_result(count, boxes, checks, pixels, incomplete=True)
            checks += 1
            pixels += h*w
            if np.array_equal(query, reference[y:y+h, x:x+w]):
                count += 1
                if len(boxes) < _MAX_RESULTS:
                    boxes.append([int(x), y, int(x+w), y+h])
    return _exact_result(count, boxes, checks, pixels)


def _find_exact(query, reference):
    paths = (_local_file(query), _local_file(reference))
    base = {"query_size": None, "reference_size": None, "method": _EXACT_METHOD,
            "coordinate_frame": "encoded-image-pixel-edges", "exif_applied": False,
            "color_space": "decoded-rgb8"}
    names = ("query", "reference")

    def abstain(reason, source):
        return {**base, "status": "abstain", "reason": reason,
                "reason_source": source, "matches": []}

    for name, path in zip(names, paths):
        if path.stat().st_size > _MAX_SOURCE_BYTES:
            return abstain("source_bytes_cap", name)
    with ExitStack() as q_scope, ExitStack() as r_scope:
        q = q_scope.enter_context(Image.open(paths[0]))
        r = r_scope.enter_context(Image.open(paths[1]))
        base.update(query_size=list(q.size), reference_size=list(r.size))
        for name, image, limit, area in (
                ("query", q, _MAX_QUERY_SIDE, _MAX_QUERY_SIDE**2),
                ("reference", r, _MAX_REFERENCE_SIDE, _MAX_REFERENCE_PIXELS)):
            w, h = image.size
            if max(w, h) > limit or w*h > area:
                return abstain("input_cap", name)
            # GIF has a bounded animation probe. Other unsupported containers
            # need no frame enumeration merely to refuse their format.
            if image.format not in ("PNG", "JPEG", "GIF"):
                return abstain("unsupported_format", name)
            # A one-frame APNG may report n_frames=1 and is_animated=False.
            # Its container is still known before decoding either image.
            if getattr(image, "custom_mimetype", None) == "image/apng":
                return abstain("animated_image", name)
            reason = animation_abstention_reason(image)
            if reason is not None:
                return abstain(reason, name)
            if image.format == "GIF":
                return abstain("unsupported_format", name)
            reason = _native_rgb8_sample_reason(image)
            if reason is not None:
                return abstain(reason, name)
            check_image_size(image)
        query_rgb, reason = _opaque_rgb(q, q.size)
        if reason is not None:
            return abstain(reason, "query")
        # Exit before explicit close for Pillow 10 compatibility. The
        # NumPy views retain independent bytes; release each decoded source.
        q_scope.close()
        q.close()
        reference_rgb, reason = _opaque_rgb(r, r.size)
        if reason is not None:
            return abstain(reason, "reference")
        r_scope.close()
        r.close()
        return {**base, **_exact_search(query_rgb, reference_rgb)}


def find_occurrences(query: str | PathLike[str], reference: str | PathLike[str], *,
                     match_mode: str = "appearance") -> dict[str, Any]:
    """Find distinct same-scale local raster patches with pixel agreement.

    Paths are local, opaque, still images. No EXIF rotation or resizing.
    Default appearance mode reports distinct witnessed patches, not absence.
    Explicit exact mode counts literal native RGB8 windows (including overlaps)
    with bounded previews and an explicit incomplete count on work exhaustion.
    """
    if not isinstance(match_mode, str) or match_mode not in MATCH_MODES:
        raise ValueError("match_mode must be appearance or exact")
    if cv2 is None:
        raise RuntimeError("local occurrence search requires OpenCV")
    if match_mode == "exact":
        return _find_exact(query, reference)
    qp, rp = _local_file(query), _local_file(reference)
    with Image.open(qp) as q, Image.open(rp) as r:
        reject_unverified_encoded_source(q)
        reject_unverified_encoded_source(r)
        qw, qh = q.size
        rw, rh = r.size
        result = {
            "query_size": [qw, qh], "reference_size": [rw, rh],
            "method": "same_scale_rgb_pixel_witness",
            "coordinate_frame": "encoded-image-pixel-edges",
            "exif_applied": False,
        }
        # Reject out-of-scope sizes before decoding pixel arrays.
        if (min(qw, qh) < _MIN_SIDE or max(qw, qh) > _MAX_QUERY_SIDE
                or max(rw, rh) > _MAX_REFERENCE_SIDE
                or rw*rh > _MAX_REFERENCE_PIXELS):
            return {**result, **_abstain("input_cap")}
        # Respect a caller's stricter Pillow pixel limit before pixel loading,
        # while preserving the operation's own input-cap abstention.
        check_image_size(q)
        check_image_size(r)
        reason = animation_abstention_reason(q) or animation_abstention_reason(r)
        if reason:
            return {**result, **_abstain(reason)}
        if not _opaque(q) or not _opaque(r):
            return {**result, **_abstain("nonopaque_image")}
        measured = _search_rgb(np.asarray(q.convert("RGB")),
                               np.asarray(r.convert("RGB")))
        return {**result, **measured}


def render_occurrences(result: dict[str, Any]) -> str:
    """Render the measured local appearances, not semantic object counts."""
    if result["method"] == _EXACT_METHOD:
        lines = ["=== EXACT NATIVE RGB8 OCCURRENCES ==="]
        for name in ("query", "reference"):
            size = result.get(f"{name}_size")
            lines.append(f"{name}: {size[0]}x{size[1]}" if size else f"{name}: not read")
        lines.append(f"status: {result['status']}")
        if result["status"] == "abstain":
            lines.append(f"Not measured: {result['reason']} ({result['reason_source']} image)")
        else:
            if result["status"] == "complete":
                lines.append(f"Exact pixel windows: {result['count']}")
            else:
                lines.append(f"Work cap: at least {result['verified_count_lower_bound']} verified windows; total unknown.")
            if result["preview_truncated"]:
                lines.append(f"Showing first {len(result['matches'])} verified positions.")
            lines.extend(f"  pixels {m['box_pixels']}" for m in result["matches"])
        lines.append("Overlapping offsets count separately. Not a count of objects.")
        return "\n".join(lines)
    lines = [
        "=== LOCAL IMAGE OCCURRENCES ===",
        f"query: {result['query_size'][0]}x{result['query_size'][1]}",
        f"reference: {result['reference_size'][0]}x{result['reference_size'][1]}",
        f"status: {result['status']}",
    ]
    if result["status"] == "abstain":
        lines.append("reason: " + result["reason"])
    elif result["status"] == "matches":
        for match in result["matches"]:
            lines.append(f"  pixels {match['box_pixels']}: mean RGB error "
                         f"{match['mean_rgb_error']:.3f}, correlation {match['correlation']:.4f}")
    else:
        lines.append("No local candidate passed the fixed pixel checks.")
    lines.append("Same-scale appearance evidence only. Not an exhaustive object count or proof of absence.")
    return "\n".join(lines)
