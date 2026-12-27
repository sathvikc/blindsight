"""Measure witnessed partial vertical overlap between local viewport rasters."""

from __future__ import annotations

from collections import defaultdict
from os import PathLike
from typing import Any

import numpy as np
from PIL import Image

from .context import check_image_size, reject_unverified_encoded_source
from .animation import animation_abstention_reason
from .image_occurrences import _local_file, _opaque

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

_MAX_SIDE = 1600
_MAX_PIXELS = 2_000_000
_MAX_PATCH_PEAKS = 32
_MAX_OFFSETS = 32
_MAX_SAMPLES = 24


def _abstain(reason: str, **evidence: Any) -> dict[str, Any]:
    return {"status": "abstain", "reason": reason, **evidence}


def _overlap(height: int, width: int, offset: int) -> tuple[list[int], list[int]]:
    a, b = max(0, offset), max(0, -offset)
    rows = height - abs(offset)
    return [0, a, width, a + rows], [0, b, width, b + rows]


def _minimum_overlap(height: int) -> int:
    return max(128, round(.28 * height))


def _edges(gray: np.ndarray) -> int:
    signed = gray.astype(np.int16)
    return sum(int(np.count_nonzero(np.abs(np.diff(signed, axis=axis)) >= 16))
               for axis in (0, 1))


def _pixel_stats(a: np.ndarray, b: np.ndarray, threshold: int) -> tuple[float, float]:
    error = np.abs(a.astype(np.int16) - b.astype(np.int16))
    return float(error.mean()), float((error.max(axis=2) > threshold).mean())


def _screen_fixed(a: np.ndarray, b: np.ndarray) -> bool:
    mean, fraction = _pixel_stats(a, b, 16)
    return mean <= 1 and fraction <= .01


def _propose(a: np.ndarray, b: np.ndarray, ga: np.ndarray,
             gb: np.ndarray) -> tuple[dict[int, int], int, int]:
    """Vote on offsets from informative same-x strips in both directions."""
    h, w = ga.shape
    votes: dict[int, int] = defaultdict(int)
    patch_count = repetitive = 0
    for sign, src, dest, gs, gd in ((1, b, a, gb, ga), (-1, a, b, ga, gb)):
        for col in range(4):
            lo, hi = col*w//4, (col+1)*w//4
            pw = min(160, hi-lo-2)
            x = lo + (hi-lo-pw)//2
            if pw < 32:
                continue
            for row in range(6):
                ylo, yhi = row*h//6, (row+1)*h//6
                ranked = []
                for y in range(ylo, max(ylo+1, yhi-48+1), 24):
                    if y + 48 > h:
                        continue
                    patch = gs[y:y+48, x:x+pw]
                    transitions = _edges(patch)
                    if transitions >= 24 and float(patch.std()) >= 6:
                        ranked.append((transitions, y))
                if not ranked:
                    continue
                _, y = max(ranked, key=lambda pair: (pair[0], -pair[1]))
                if _screen_fixed(src[y:y+48, x:x+pw], dest[y:y+48, x:x+pw]):
                    continue
                patch_count += 1
                scores = cv2.matchTemplate(
                    gd[:, x:x+pw], gs[y:y+48, x:x+pw], cv2.TM_CCOEFF_NORMED).ravel()
                peaks = np.flatnonzero(
                    np.isfinite(scores) & (scores >= .97)
                    & (scores >= np.r_[-np.inf, scores[:-1]])
                    & (scores >= np.r_[scores[1:], -np.inf]))
                if len(peaks) > _MAX_PATCH_PEAKS:
                    repetitive += 1
                    continue
                for hit in peaks:
                    d = sign * (int(hit) - y)
                    if d and h - abs(d) >= _minimum_overlap(h):
                        votes[d] += 1
    return {d: n for d, n in votes.items() if n >= 2}, patch_count, repetitive


def _verify(a: np.ndarray, b: np.ndarray, ga: np.ndarray, gb: np.ndarray,
            offset: int) -> dict[str, Any]:
    """Verify original full-RGB tiles; exclude independently screen-fixed tiles."""
    h, w = ga.shape
    first, second = _overlap(h, w, offset)
    ay, by = first[1], second[1]
    n = first[3] - ay
    eligible = excluded = informative = matches = area = 0
    errors: list[float] = []
    samples: list[dict[str, Any]] = []
    rows: set[int] = set()
    cols: set[int] = set()
    for y in range(0, n, 32):
        th = min(32, n-y)
        if th < 16:
            continue
        ya, yb = ay+y, by+y
        for x in range(0, w, 64):
            tw = min(64, w-x)
            if tw < 16:
                continue
            p = ga[ya:ya+th, x:x+tw]
            q = gb[yb:yb+th, x:x+tw]
            if not ((float(p.std()) >= 8 and _edges(p) >= 12)
                    or (float(q.std()) >= 8 and _edges(q) >= 12)):
                continue
            informative += 1
            ap = a[ya:ya+th, x:x+tw]
            bp = b[yb:yb+th, x:x+tw]
            if (_screen_fixed(ap, b[ya:ya+th, x:x+tw])
                    or _screen_fixed(bp, a[yb:yb+th, x:x+tw])):
                excluded += 1
                continue
            eligible += 1
            mean, fraction = _pixel_stats(ap, bp, 24)
            if mean > 3 or fraction > .015:
                continue
            matches += 1
            area += tw*th
            errors.append(mean)
            rows.add(y)
            cols.add(x)
            if len(samples) < _MAX_SAMPLES:
                samples.append({
                    "first": [x, ya, x+tw, ya+th],
                    "second": [x, yb, x+tw, yb+th],
                    "mean_rgb_error": mean,
                    "fraction_error_gt24": fraction,
                })

    fraction = matches / max(eligible, 1)
    area_fraction = area / (w*n)
    supported = (matches >= 8 and fraction >= .8 and area_fraction >= .035
                 and len(rows) >= 3 and max(rows, default=0) - min(rows, default=0) >= .35*n
                 and len(cols) >= 2)
    return {
        "offset": offset, "first_overlap": first, "second_overlap": second,
        "supported": bool(supported), "matched_tiles": matches,
        "eligible_tiles": eligible, "excluded_fixed_tiles": excluded,
        "informative_tiles": informative, "matched_area": area,
        "matched_overlap_fraction": area_fraction,
        "mean_matched_tile_error": float(np.mean(errors)) if errors else None,
        "sample_tiles": samples,
    }


def _search(a: np.ndarray, b: np.ndarray) -> dict[str, Any]:
    if np.array_equal(a, b):
        return {"status": "identical_raster", "reason": "no_displacement_claim"}
    ga = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    gb = cv2.cvtColor(b, cv2.COLOR_RGB2GRAY)
    votes, count, repetitive = _propose(a, b, ga, gb)
    evidence = {"candidate_count": len(votes), "patch_count": count,
                "repetitive_patches": repetitive}
    if not votes:
        return _abstain("no_candidate", **evidence)
    if len(votes) > _MAX_OFFSETS:
        return _abstain("candidate_cap", **evidence)
    results = [_verify(a, b, ga, gb, d) | {"proposal_votes": votes[d]}
               for d in sorted(votes)]
    accepted = [r for r in results if r["supported"]]
    if not accepted:
        return _abstain("insufficient_moving_evidence", **evidence)
    if max(r["offset"] for r in accepted) - min(r["offset"] for r in accepted) > 1:
        return _abstain("ambiguous_offsets",
                        competing_offsets=[r["offset"] for r in accepted], **evidence)
    best = min(accepted, key=lambda r: (r["mean_matched_tile_error"],
                                       -r["matched_area"], r["offset"]))
    return {"status": "aligned", **best, **evidence}


def measure_viewport_overlap(first: str | PathLike[str],
                             second: str | PathLike[str]) -> dict[str, Any]:
    """Measure a signed integer vertical raster displacement or abstain.

    A positive offset means the matched content is that many pixels higher
    in the second image. This does not establish actual scroll, page identity,
    or that every pixel of the geometric overlap matched. Local opaque
    still images of equal dimensions only; no stitching or EXIF rotation.
    """
    if cv2 is None:
        raise RuntimeError("viewport overlap requires OpenCV")
    a_path, b_path = _local_file(first), _local_file(second)
    with Image.open(a_path) as a, Image.open(b_path) as b:
        reject_unverified_encoded_source(a)
        reject_unverified_encoded_source(b)
        w, h = a.size
        result = {"first_size": list(a.size), "second_size": list(b.size),
                  "method": "vertical_moving_tile_witness",
                  "coordinate_frame": "encoded-image-pixel-edges",
                  "exif_applied": False}
        if a.size != b.size:
            return {**result, **_abstain("different_dimensions")}
        if w < 160 or h < 200 or max(w, h) > _MAX_SIDE or w*h > _MAX_PIXELS:
            return {**result, **_abstain("input_cap")}
        # Respect a caller's stricter Pillow pixel limit before pixel loading,
        # while preserving the operation's own input-cap abstention.
        check_image_size(a)
        check_image_size(b)
        reason = animation_abstention_reason(a) or animation_abstention_reason(b)
        if reason:
            return {**result, **_abstain(reason)}
        if not _opaque(a) or not _opaque(b):
            return {**result, **_abstain("nonopaque_image")}
        return {**result, **_search(np.asarray(a.convert("RGB")),
                                  np.asarray(b.convert("RGB")))}


def render_viewport_overlap(result: dict[str, Any]) -> str:
    lines = ["=== VERTICAL VIEWPORT OVERLAP ===",
             f"first: {result['first_size'][0]}x{result['first_size'][1]}",
             f"second: {result['second_size'][0]}x{result['second_size'][1]}",
             f"status: {result['status']}"]
    if result["status"] == "aligned":
        lines.extend([
            f"signed vertical offset: {result['offset']} px (positive = content higher in second)",
            f"first geometric overlap: {result['first_overlap']}",
            f"second geometric overlap: {result['second_overlap']}",
            f"moving pixel witnesses: {result['matched_tiles']}/{result['eligible_tiles']} informative eligible tiles; "
            f"{result['excluded_fixed_tiles']} screen-fixed tiles excluded",
            f"matched informative tile area: {result['matched_overlap_fraction']:.1%} of geometric overlap",
        ])
    else:
        lines.append("reason: " + result["reason"])
    lines.append("Measured appearance only. Not proof of actual scroll, page identity or complete pixel equality.")
    return "\n".join(lines)
