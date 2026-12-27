"""Opt-in same-scale raster patch search with full-pixel appearance witnesses."""

from __future__ import annotations

from os import PathLike
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .context import check_image_size, reject_unverified_encoded_source
from .animation import animation_abstention_reason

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
    if "A" not in image.getbands() and "a" not in image.getbands() and "transparency" not in image.info:
        return True
    return image.convert("RGBA").getchannel("A").getextrema() == (255, 255)


def find_occurrences(query: str | PathLike[str], reference: str | PathLike[str]) -> dict[str, Any]:
    """Find distinct same-scale local raster patches with pixel agreement.

    Paths are local, opaque, still images. No EXIF rotation or resizing.
    An empty match list cannot establish that an object or altered patch
    is absent. Ambiguity and resource caps return no partial count.
    """
    if cv2 is None:
        raise RuntimeError("local occurrence search requires OpenCV")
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
