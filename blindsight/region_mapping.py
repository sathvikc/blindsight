"""Compose existing local appearance geometry without decoding another image."""
from __future__ import annotations

import math
from typing import Any

from .context import _EXIF_TRANSFORMS

DIRECTIONS = ("query_to_reference", "reference_to_query")
_METHODS = ("sift_similarity_pixel_check", "sift_similarity_bounded_change_check")
# Native decoder dimensions fit signed 32-bit pixel axes. This also ensures
# that pixel edges divided into normalized MCP coordinates round-trip safely.
_MAX_AXIS = 2**31 - 1


def _number(value, label: str) -> float:
    if type(value) not in (int, float):
        raise ValueError(f"{label} must be finite numeric evidence")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{label} must be finite numeric evidence") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} must be finite numeric evidence")
    return result


def _size(value, label: str) -> tuple[int, int]:
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or any(type(n) is not int or not 1 <= n <= _MAX_AXIS for n in value)):
        raise ValueError(f"{label} must contain two positive integer pixel dimensions")
    return tuple(value)


def _box(value) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError("region must contain four normalized image edges")
    x0, y0, x1, y1 = (_number(v, "region edge") for v in value)
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise ValueError("region must be nonempty and inside normalized image bounds")
    return [x0, y0, x1, y1]


def _corners(box):
    x0, y0, x1, y1 = box
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _matrix(value, rows: int, cols: int, label: str) -> list[list[float]]:
    if (not isinstance(value, (list, tuple)) or len(value) != rows
            or any(not isinstance(row, (list, tuple)) or len(row) != cols for row in value)):
        raise ValueError(f"{label} must have shape {rows}x{cols}")
    return [[_number(n, label) for n in row] for row in value]


def _apply(matrix, points):
    try:
        result = [[math.fsum((a*x, b*y, c)) for a, b, c in matrix] for x, y in points]
    except (ValueError, OverflowError) as exc:
        raise ValueError("nonfinite transformed coordinates") from exc
    if any(not math.isfinite(v) for p in result for v in p):
        raise ValueError("nonfinite transformed coordinates")
    return result


def _working_size(value, native, label):
    working = _size(value, label)
    scale = max(working) / max(native)
    if scale > 1 or working != tuple(max(1, round(n*scale)) for n in native):
        raise ValueError(f"{label} does not match the native image extent")
    return working


def _geometry(location):
    query = _size(location.get("query_size"), "query_size")
    reference = _size(location.get("reference_size"), "reference_size")
    qw, qh = _working_size(location.get("query_working_size"), query, "query_working_size")
    rw, rh = _working_size(location.get("reference_working_size"), reference, "reference_working_size")
    matrix = _matrix(location.get("query_to_reference"), 2, 3, "query_to_reference")
    expected = _matrix(location.get("reference_quad"), 4, 2, "reference_quad")
    actual = _apply(matrix, _corners([0, 0, 1, 1]))
    # Matrix is serialized to 10 decimal places, quad to 8. Their independent
    # rounding errors are bounded by 5.15e-9 normalized units.
    if any(abs(a-b) > 1e-8 for p, q in zip(actual, expected) for a, b in zip(p, q)):
        raise ValueError("reference_quad is inconsistent with the measured transform")

    # The measured similarity is in working pixels, not normalized axes.
    # Bound roundoff from the stored 10-decimal matrix coefficients.
    (a, b, tx), (c, d, ty) = matrix
    A, B, C, D = a*rw/qw, b*rw/qh, c*rh/qw, d*rh/qh
    rounding = 6e-11 * max(rw/qw + rh/qh, rw/qh + rh/qw)
    scale = max(abs(A), abs(B), abs(C), abs(D))
    tolerance = rounding + 1e-12*scale
    det = a*d-b*c
    if (not all(map(math.isfinite, (A, B, C, D, det, tolerance)))
            or det <= 0 or scale <= tolerance or abs(A-D) > tolerance or abs(B+C) > tolerance):
        raise ValueError("transform is not an invertible measured working-pixel similarity")

    evidence = location.get("evidence")
    if not isinstance(evidence, dict):
        raise ValueError("location residual evidence is missing")
    median = _number(evidence.get("median_residual_reference_working_px"), "median residual")
    maximum = _number(evidence.get("max_residual_reference_working_px"), "maximum residual")
    if not 0 <= median <= maximum:
        raise ValueError("location residual evidence is inconsistent")
    residual = {"median_residual_reference_working_px": median,
                "max_residual_reference_working_px": maximum,
                "reference_working_size": [rw, rh]}
    return query, reference, matrix, det, residual


def _native_crop_orientation(orientation, size):
    """Validate optional source orientation against its actual native contract.

    Untagged native crops emit no source_orientation. A tagged native crop
    reports the original encoded/decoded dimensions, not the crop extent.
    Display-only fields never occur on this native metadata object.
    """
    if orientation is None:
        return
    if (not isinstance(orientation, dict)
            or orientation.get("coordinate_frame") != "encoded-image-normalized"
            or orientation.get("exif_applied") is not False
            or any(key in orientation for key in ("requested_frame", "analyzed_size", "applied_by"))):
        raise ValueError("display or decoder-oriented crop is unsupported")
    if (_size(orientation.get("encoded_size"), "crop encoded orientation size") != size
            or _size(orientation.get("decoded_size"), "crop decoded orientation size") != size):
        raise ValueError("crop source orientation dimensions do not match the location source")
    # The original native metadata is either a valid EXIF tag (with a
    # hypothetical display transform) or an invalid tag with null fields.
    # Neither branch applies that transform to the measured native pixels.
    if not all(key in orientation for key in ("code", "valid", "transform", "display_size")):
        raise ValueError("crop source orientation metadata is incomplete")
    code, valid = orientation["code"], orientation["valid"]
    if code is not None and type(code) is not int:
        raise ValueError("crop source orientation code is malformed")
    expected_valid = code in _EXIF_TRANSFORMS
    if valid is not expected_valid:
        raise ValueError("crop source orientation validity is inconsistent")
    if expected_valid:
        expected_display = size[::-1] if code in (5, 6, 7, 8) else size
        if (orientation["transform"] != _EXIF_TRANSFORMS[code]
                or _size(orientation["display_size"], "crop display orientation size") != expected_display):
            raise ValueError("crop source orientation display metadata is inconsistent")
    elif orientation["transform"] is not None or orientation["display_size"] is not None:
        raise ValueError("invalid crop source orientation must not claim a display transform")


def _crop_source_region(crop, region, size):
    if not isinstance(crop, dict):
        raise ValueError("crop must be native inspect_region JSON or its region metadata")
    descriptor = crop if "region" in crop else None
    if descriptor is not None:
        if "source_page" in descriptor:
            raise ValueError("selected TIFF page crop is unsupported by pairwise mapping")
        if "source_frame" in descriptor:
            raise ValueError("animated or uncertain frame crop is unsupported")
        _native_crop_orientation(descriptor.get("source_orientation"), size)
        crop = descriptor["region"]
    if not isinstance(crop, dict):
        raise ValueError("crop region metadata is missing")
    if ("page_index" in crop or crop.get("coordinate_frame") != "crop-local-encoded"
            or crop.get("exif_applied") is not False
            or crop.get("requested_frame") not in (None, "native")):
        raise ValueError("crop must use native encoded coordinates")
    if _size([crop.get("original_width"), crop.get("original_height")], "crop source size") != size:
        raise ValueError("crop dimensions do not match the location source")
    pixels = crop.get("box_pixels")
    if (not isinstance(pixels, (list, tuple)) or len(pixels) != 4
            or any(type(n) is not int for n in pixels)):
        raise ValueError("crop must specify four integer source pixel edges")
    left, top, right, bottom = pixels
    w, h = size
    if not (0 <= left < right <= w and 0 <= top < bottom <= h
            and right-left >= 4 and bottom-top >= 4):
        raise ValueError("crop pixel edges are outside the location source or smaller than 4x4")
    if descriptor is not None and _size([descriptor.get("width"), descriptor.get("height")],
                                         "crop descriptor size") != (right-left, bottom-top):
        raise ValueError("crop descriptor dimensions do not match its pixel edges")
    x0, y0, x1, y1 = region
    return [(left+x0*(right-left))/w, (top+y0*(bottom-top))/h,
            (left+x1*(right-left))/w, (top+y1*(bottom-top))/h]


def _enclose(value: float, dimension: int, *, upper: bool) -> int:
    # Exact outward rounding of the represented finite float, even near an
    # integer edge where a floating-point multiplication could round inward.
    numerator, denominator = value.as_integer_ratio()
    n = numerator * dimension
    return -(-n//denominator) if upper else n//denominator


def _validated_location(location, abstain):
    """Shared supplied-evidence checks; preserve the original mapper refusals."""
    if not isinstance(location, dict):
        raise ValueError("location must be a measured location or comparison object")

    if "location" in location:
        if location.get("status") == "abstain":
            return abstain("comparison_not_supported")
        if (location.get("status") != "compared" or "reason" in location
                or not isinstance(location["location"], dict)):
            raise ValueError("expected successful comparison location evidence")
        location = location["location"]
    if location.get("status") == "abstain":
        reason = location.get("reason")
        return abstain("location_not_mapped", **({"location_reason": reason} if isinstance(reason, str) else {}))
    if location.get("status") != "mapped":
        raise ValueError("expected mapped location evidence")
    if "reason" in location or "exact_duplicate_boxes" in location:
        raise ValueError("mapped location contradicts refusal metadata")
    if (location.get("coordinate_frame") != "encoded-image-normalized"
            or location.get("exif_applied") is not False):
        return abstain("unsupported_coordinate_frame")
    if location.get("method") not in _METHODS:
        return abstain("unsupported_location_method")
    if any(key in location for key in ("query_source_frame", "reference_source_frame")):
        return abstain("unsupported_source_frame")
    return _geometry(location)


def map_region(location: dict[str, Any], region: list[float] | tuple[float, ...], *,
               direction: str = "query_to_reference", crop: dict[str, Any] | None = None) -> dict[str, Any]:
    """Map one supplied rectangle using a measured location; perform no image I/O.

    Accept locate_image JSON or a successful compare_images JSON. Coordinates
    are normalized encoded-image edges (crop-local only when crop metadata is
    supplied). The resulting rectangle encloses the estimated target polygon;
    it is not a rotated crop or a guaranteed bound on alignment error.
    """
    if direction not in DIRECTIONS:
        raise ValueError("direction must be query_to_reference or reference_to_query")
    region = _box(region)
    def abstain(reason, **details):
        return {"status": "abstain", "direction": direction, "reason": reason, **details}

    resolved = _validated_location(location, abstain)
    if isinstance(resolved, dict):
        return resolved
    query, reference, matrix, det, residual = resolved
    source, target = (query, reference) if direction == DIRECTIONS[0] else (reference, query)
    if crop is not None:
        region = _box(_crop_source_region(crop, region, source))
    if direction == DIRECTIONS[1]:
        (a, b, tx), (c, d, ty) = matrix
        matrix = [[d/det, -b/det, (b*ty-d*tx)/det],
                  [-c/det, a/det, (c*tx-a*ty)/det]]
    quad = _apply(matrix, _corners(region))
    if any(not 0 <= v <= 1 for point in quad for v in point):
        return abstain("target_region_outside_image")
    xs, ys = zip(*quad)
    bounds = [min(xs), min(ys), max(xs), max(ys)]
    w, h = target
    pixels = [_enclose(bounds[0], w, upper=False), _enclose(bounds[1], h, upper=False),
              _enclose(bounds[2], w, upper=True), _enclose(bounds[3], h, upper=True)]
    if pixels[2]-pixels[0] < 4 or pixels[3]-pixels[1] < 4:
        return abstain("target_crop_too_small")
    edges = [pixels[0]/w, pixels[1]/h, pixels[2]/w, pixels[3]/h]
    return {"status": "mapped", "direction": direction,
            "coordinate_frame": "encoded-image-normalized",
            "source_size": list(source), "target_size": list(target),
            "source_bbox": region, "target_quad": quad, "target_bbox": bounds,
            "target_box_pixels": pixels,
            "inspect_region": {**dict(zip(("x0", "y0", "x1", "y1"), edges)),
                               "coordinate_frame": "native", "frame_index": 0},
            "alignment_residual": residual}


def render_region_mapping(result: dict[str, Any]) -> str:
    lines = ["=== MAPPED REGION ===", f"status: {result['status']}",
             f"direction: {result['direction']}"]
    if result["status"] == "abstain":
        lines.append("reason: " + result["reason"])
        if "location_reason" in result:
            lines.append("location: " + result["location_reason"])
    else:
        lines.append("estimated target polygon (source TL TR BR BL): " + str(result["target_quad"]))
        lines.append("enclosing target native pixel edges: " + str(result["target_box_pixels"]))
        lines.append("inspect_region arguments (add the same target source): " + str(result["inspect_region"]))
        lines.append("Enclosure may include pixels outside the polygon; alignment error is not bounded by this box.")
    return "\n".join(lines)
