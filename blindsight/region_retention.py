"""Measure estimated geometric coverage of a reference rectangle in a derivative."""
from __future__ import annotations

from fractions import Fraction
import math
from typing import Any

from .region_mapping import _box, _corners, _crop_source_region, _validated_location

# A one-working-pixel guard is the smallest useful warning around the
# boundary of the fitted derivative footprint, not a statistical error bound.
_MIN_GUARD_REFERENCE_PX = 1.0


def _clip_axis(poly, axis, edge, keep_greater):
    """Exact convex half-plane clipping on represented evidence."""
    if not poly:
        return []
    def inside(p):
        return p[axis] >= edge if keep_greater else p[axis] <= edge
    result = []
    previous = poly[-1]
    was_inside = inside(previous)
    for point in poly:
        now_inside = inside(point)
        if was_inside != now_inside:
            t = (edge - previous[axis]) / (point[axis] - previous[axis])
            cross = tuple(a + t*(b-a) for a,b in zip(previous,point))
            if not result or result[-1] != cross:
                result.append(cross)
        if now_inside and (not result or result[-1] != point):
            result.append(point)
        previous, was_inside = point, now_inside
    if len(result) > 1 and result[0] == result[-1]:
        result.pop()
    return result


def _clip(poly, lo_x, lo_y, hi_x, hi_y):
    if lo_x >= hi_x or lo_y >= hi_y:
        return []
    for axis, edge, greater in ((0,lo_x,True), (1,lo_y,True),
                                (0,hi_x,False), (1,hi_y,False)):
        poly = _clip_axis(poly, axis, edge, greater)
    return poly


def _area(poly):
    # Exact arithmetic avoids cancellation on tiny, nearly touching polygons.
    if len(poly) < 3:
        return Fraction(0)
    return abs(sum((a[0]*b[1] - a[1]*b[0]
                    for a,b in zip(poly, poly[1:]+poly[:1])), Fraction(0))) / 2


def _fraction(area, total):
    if area == 0:
        return 0.0
    if area == total:
        return 1.0
    value = float(area / total)
    # A mathematically partial ratio should not display as exactly 0 or 1.
    return min(math.nextafter(1.0, 0.0), max(math.nextafter(0.0, 1.0), value))


def measure_region_retention(location: dict[str, Any],
                             region: list[float] | tuple[float, ...], *,
                             crop: dict[str, Any] | None = None) -> dict[str, Any]:
    """Estimate how much of a reference rectangle falls inside the located query.

    The query is the derivative; the reference is the master. Supply existing
    measured encoded-frame location or successful comparison JSON. This helper
    opens no files or checks pixels. A residual-based boundary guard declines
    classification close to the fitted edge; it is not an alignment error bound.
    """
    region = _box(region)

    def indeterminate(reason, **details):
        return {"status": "indeterminate", "reason": reason,
                "region_pixel_agreement": "not_measured", **details}

    resolved = _validated_location(location, indeterminate)
    if isinstance(resolved, dict):
        return resolved
    query, reference, matrix, _, residual = resolved
    if crop is not None:
        region = _box(_crop_source_region(crop, region, reference))

    # Exact rational arithmetic for the *represented* normalized transform.
    # The existing estimator's rounded values remain estimates, not truth.
    a,b,tx,c,d,ty = (Fraction(v) for row in matrix for v in row)
    det = a*d-b*c
    if det <= 0:
        raise ValueError("transform has no positive exact determinant")
    inv = [((d*(x-tx)-b*(y-ty))/det, (-c*(x-tx)+a*(y-ty))/det)
           for x,y in ((Fraction(x),Fraction(y)) for x,y in _corners(region))]
    total = _area(inv)
    if total <= 0:
        raise ValueError("required rectangle has no transformed area")
    visible = _clip(inv, 0, 0, 1, 1)
    area = _area(visible)
    # Convert a reference working-pixel guard to normalized query-edge
    # distances. Perpendicular distance, rather than an axis-aligned
    # bounding box, also handles the small normalized-axis rounding mismatch.
    rw,rh = residual["reference_working_size"]
    ax,ay,bx,by = a*rw,c*rh,b*rw,d*rh
    cross = ax*by-ay*bx
    # math.hypot may overflow for fabricated extreme geometry; refuse cleanly.
    u = math.hypot(float(ax),float(ay))
    v = math.hypot(float(bx),float(by))
    if not (math.isfinite(u) and math.isfinite(v) and u > 0 and v > 0):
        raise ValueError("reference working-pixel edge lengths are unsupported")
    guard = max(_MIN_GUARD_REFERENCE_PX, residual["max_residual_reference_working_px"])
    gx = Fraction(guard)*Fraction(v)/cross
    gy = Fraction(guard)*Fraction(u)/cross
    inner = _area(_clip(inv, gx, gy, 1-gx, 1-gy))
    outer = _area(_clip(inv, -gx, -gy, 1+gx, 1+gy))
    if not 0 <= inner <= area <= outer <= total:
        raise ValueError("inconsistent clipped area")
    estimate = "outside" if area == 0 else "fully_retained" if area == total else "partial"
    if outer == 0:
        status = "outside"
    elif inner == total:
        status = "fully_retained"
    elif inner > 0 and outer < total:
        status = "partial"
    else:
        status = "indeterminate"
    # Edge/point contacts have zero area, not visible material.
    if area == 0:
        visible = []
    result = {
        "status": status,
        "coordinate_frame": "encoded-image-normalized",
        "reference_size": list(reference),
        "query_size": list(query),
        "reference_bbox": region,
        "estimated_status": estimate,
        "estimated_visible_fraction": _fraction(area,total),
        "visible_query_polygon": [[float(x),float(y)] for x,y in visible],
        "guard_reference_working_px": guard,
        "guarded_fraction_interval": [_fraction(inner,total), _fraction(outer,total)],
        "alignment_residual": residual,
        "region_pixel_agreement": "not_measured",
    }
    if status == "indeterminate":
        result["reason"] = "near_alignment_boundary"
    return result


def render_region_retention(result: dict[str, Any]) -> str:
    lines = ["=== REGION RETENTION ===", f"status: {result['status']}"]
    if "reason" in result:
        lines.append("reason: " + result["reason"])
    if "location_reason" in result:
        lines.append("location: " + result["location_reason"])
    if "estimated_status" in result:
        lines.extend([
            f"estimated geometric coverage: {result['estimated_visible_fraction']:.6%} ({result['estimated_status']})",
            "visible derivative polygon: " + str(result["visible_query_polygon"]),
            "boundary guard (reference working px): " + str(result["guard_reference_working_px"]),
            "guarded fraction interval: " + str(result["guarded_fraction_interval"]),
            "The guard is a sensitivity check, not an alignment error bound.",
        ])
    lines.append("Required-region pixel agreement: not measured. No content or provenance guarantee.")
    return "\n".join(lines)
