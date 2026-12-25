"""Opt-in evidence for locating a whole query raster in a reference raster."""
from __future__ import annotations

import math
from os import PathLike

import numpy as np
from .context import load_context
from .animation import frame_notice

try:
    import cv2
except ImportError:  # optional at import, consistent with extraction modules
    cv2 = None

# Cap both working rasters and descriptors; matching is bounded all-pairs.
_MAX_SIDE = 1200
_MAX_FEATURES = 1800
_MIN_FEATURES = 12
_RATIO = .80
_RANSAC_ERROR = 3.0  # reference working pixels, compensates interpolation
_MIN_INLIER_FRACTION = .60
_MIN_HULL_FRACTION = .10  # reject a cluster in one corner of a query
_MIN_SPAN = .35
_MIN_GRID_CELLS = 6
_MIN_COVERAGE = .97
_MIN_COMPARISON_CELL_RETENTION = .20  # small cells may contain a localized patch
_MAX_MEAN_ERROR = 14  # pixel intensity agreement after fixed smoothing
_MAX_CELL_ERROR = 28  # guard against a matching logo inside unrelated content
_MAX_EDGE_MEAN = 32
_MIN_EDGE_PIXELS = 60
_MAX_MEDIAN_RESIDUAL = 1.7
_ALT_DISTANCE = 240  # SIFT L2 descriptor units; competing plausible match
_ALT_RATIO = 1.45
# Exact native RGB witness search only, after the existing strict checks.
_EXACT_ROW_MATCH_CAP = 8192
_EXACT_FULL_CHECK_CAP = 128
_EXACT_FULL_PIXEL_BUDGET = 16_000_000


def _features(gray):
    detector = cv2.SIFT_create(nfeatures=_MAX_FEATURES)
    kp, descriptors = detector.detectAndCompute(gray, None)
    if descriptors is None:
        return np.empty((0, 2), np.float32), None
    # OpenCV can exceed nfeatures when responses tie. Keep a deterministic cap.
    ids = sorted(range(len(kp)), key=lambda i: (-kp[i].response, *kp[i].pt, kp[i].size, kp[i].angle))[:_MAX_FEATURES]
    pts = np.array([kp[i].pt for i in ids], dtype=np.float32)
    return pts, np.ascontiguousarray(descriptors[ids])


def _unique_matches(pairs, query_pts, ref_pts):
    """Multiple orientations at the same pixel shouldn't count as independent."""
    used_q, used_r = set(), set()
    keep = []
    for m in sorted(pairs, key=lambda a: (a.distance, a.queryIdx, a.trainIdx)):
        a = tuple(np.rint(query_pts[m.queryIdx] / 2).astype(int))
        b = tuple(np.rint(ref_pts[m.trainIdx] / 2).astype(int))
        if a in used_q or b in used_r:
            continue
        used_q.add(a)
        used_r.add(b)
        keep.append(m)
    return keep


def _spatial(query, shape):
    h, w = shape
    span = np.ptp(query, axis=0) / [w, h]
    hull = cv2.convexHull(np.asarray(query, np.float32))
    fraction = cv2.contourArea(hull) / (w * h)
    cells = {(min(3, int(4*x/w)), min(3, int(4*y/h))) for x, y in query}
    return float(fraction), float(min(span)), cells


def _fit(pairs, qpts, rpts, shape):
    pairs = _unique_matches(pairs, qpts, rpts)
    if len(pairs) < _MIN_FEATURES:
        return None, "insufficient_distinct_matches"
    q = qpts[[m.queryIdx for m in pairs]]
    r = rpts[[m.trainIdx for m in pairs]]
    matrix, mask = cv2.estimateAffinePartial2D(
        q, r, method=cv2.RANSAC, ransacReprojThreshold=_RANSAC_ERROR,
        maxIters=2000, confidence=.99, refineIters=20)
    if matrix is None or mask is None or not np.isfinite(matrix).all():
        return None, "no_supported_similarity"
    # Re-evaluate the actual refined fit instead of trusting the initial mask.
    residual = np.linalg.norm(q @ matrix[:, :2].T + matrix[:, 2] - r, axis=1)
    good = residual <= _RANSAC_ERROR
    count = int(good.sum())
    if count < _MIN_FEATURES or count / len(pairs) < _MIN_INLIER_FRACTION:
        return None, "insufficient_consistent_matches"
    median = float(np.median(residual[good]))
    if median > _MAX_MEDIAN_RESIDUAL:
        return None, "large_feature_residual"
    q, r = q[good], r[good]
    fraction, span, cells = _spatial(q, shape)
    if fraction < _MIN_HULL_FRACTION or span < _MIN_SPAN or len(cells) < _MIN_GRID_CELLS:
        return None, "matches_too_concentrated"
    return {
        "matrix": matrix, "query": q, "reference": r, "count": count,
        "matches": len(pairs), "median": median,
        "max": float(residual[good].max()), "hull": fraction, "cells": len(cells),
    }, None


def _pixel_agreement(matrix, query, reference, *, exclusion=None):
    """Independent broad appearance check; not a proof that all pixels match."""
    qh,qw = query.shape[:2]
    rh,rw = reference.shape[:2]
    # Whole query location, not a small common patch. Test all four boundaries.
    corners = np.array([[0,0],[qw-1,0],[qw-1,qh-1],[0,qh-1]],dtype=float)
    mapped = corners @ matrix[:, :2].T + matrix[:,2]
    if (mapped < -3).any() or (mapped[:,0] > rw+2).any() or (mapped[:,1] > rh+2).any():
        return None, "query_not_inside_reference"
    aligned = cv2.warpAffine(reference, matrix, (qw,qh),
                             flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
    valid = cv2.warpAffine(np.ones((rh,rw),np.uint8), matrix, (qw,qh),
                           flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP).astype(bool)
    # Exclude interpolation/blur border; no extrapolated pixels are witnesses.
    valid = cv2.erode(valid.astype(np.uint8), np.ones((5,5),np.uint8),
                      borderType=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)
    # Erosion also removes 2 px around a perfectly covered query, so check
    # coverage against the 2 px interior rather than penalizing small inputs.
    coverage = float(valid.sum()/max(1,(qw-4)*(qh-4)))
    if coverage < _MIN_COVERAGE:
        return None, "insufficient_overlap"
    if exclusion is not None:
        # Called only by the distinct change-comparison operation. Require
        # broad retained evidence, never relax the strict locator's defaults.
        retained = valid & ~exclusion
        for yy in np.array_split(np.arange(qh),4):
            for xx in np.array_split(np.arange(qw),4):
                grid=np.ix_(yy,xx)
                if retained[grid].sum() < _MIN_COMPARISON_CELL_RETENTION*valid[grid].sum():
                    return None, "comparison_grid_coverage"
        valid=retained
    q = cv2.GaussianBlur(query,(5,5),1.0).astype(np.float32)
    r = cv2.GaussianBlur(aligned,(5,5),1.0).astype(np.float32)
    error = np.abs(q-r).mean(axis=2)
    mean = float(error[valid].mean())
    if mean > _MAX_MEAN_ERROR:
        return None, "pixel_disagreement"
    # Grid coverage prevents a tiny bright logo shared by different screenshots
    # from vouching for the rest. Inspect textured pixels separately because
    # sparse charts and documents contain large white regions.
    qgray = cv2.cvtColor(q, cv2.COLOR_RGB2GRAY)
    rgray = cv2.cvtColor(r, cv2.COLOR_RGB2GRAY)
    def edge(gray):
        return cv2.magnitude(cv2.Sobel(gray,cv2.CV_32F,1,0),cv2.Sobel(gray,cv2.CV_32F,0,1))
    ink = (np.maximum(edge(qgray),edge(rgray)) > 45)&valid
    if int(ink.sum()) < _MIN_EDGE_PIXELS:
        return None, "insufficient_pixel_detail"
    edge_mean = float(error[ink].mean())
    if edge_mean > _MAX_EDGE_MEAN:
        return None, "edge_pixel_disagreement"
    cells = []
    for yy in np.array_split(np.arange(qh),4):
        for xx in np.array_split(np.arange(qw),4):
            grid = np.ix_(yy,xx)
            valid_cell=valid[grid]
            if valid_cell.any():
                cells.append(float(error[grid][valid_cell].mean()))
    if max(cells) > _MAX_CELL_ERROR:
        return None, "localized_pixel_disagreement"
    return {"coverage":coverage,"mean_absolute_rgb_error":mean,
            "max_grid_mean_rgb_error":max(cells),"edge_mean_rgb_error":edge_mean,
            "edge_pixel_count":int(ink.sum())}, None


def _alternative(rows, fitted, qpts, rpts, qshape, query, reference, pixel_check=_pixel_agreement):
    """Look for a competing fitted placement among nearby descriptor matches.

    This is bounded evidence against repetitive images, not exhaustive search.
    """
    M=fitted["matrix"]
    pairs=[]
    for row in rows:
        if not row:
            continue
        first=row[0]
        at=qpts[first.queryIdx]@M[:,:2].T+M[:,2]
        for m in row:
            if m.distance > _ALT_DISTANCE or m.distance > max(20,first.distance*_ALT_RATIO):
                break
            if np.linalg.norm(rpts[m.trainIdx]-at)>10:
                pairs.append(m)
                break
    fit,_=_fit(pairs,qpts,rpts,qshape)
    if fit is None:
        return False
    alt=fit["matrix"]
    h,w=qshape
    corners=np.array([[0,0],[w-1,0],[w-1,h-1],[0,h-1]],float)
    delta=np.linalg.norm(corners@(M[:,:2]-alt[:,:2]).T+M[:,2]-alt[:,2],axis=1)
    if delta.max()<max(10,.04*math.hypot(w,h)):
        return False
    pixels,_=pixel_check(alt,query,reference)
    return pixels is not None


def _exact_translation_duplicates(query, reference):
    """Find two exact native RGB translations, or stop at explicit limits.

    A complete matching row is a necessary condition for exact pixel equality.
    Search its bytes at pixel-aligned offsets, then independently verify the
    full query. None of the approximate feature or pixel-fit thresholds change.
    The private result records caps; only two verified boxes affect the caller.
    """
    h, w = query.shape[:2]
    rh, rw = reference.shape[:2]
    result = {"status": "not_found", "boxes": [], "row_matches": 0,
              "full_checks": 0, "checked_pixels": 0}
    if (h > rh or w > rw or (h == rh and w == rw)
            or min(h, w) < 1 or max(h, w, rh, rw) > _MAX_SIDE):
        return result

    # A row with many color transitions tends to have fewer exact accidental
    # matches. The optimization cannot discard a genuine exact copy.
    transitions = np.count_nonzero(np.any(query[:, 1:] != query[:, :-1], axis=2), axis=1)
    anchor = int(np.argmax(transitions))
    opposite = np.arange(h//2, h) if anchor < h//2 else np.arange(0, h//2)
    second = int(opposite[np.argmax(transitions[opposite])]) if opposite.size else anchor
    needle = query[anchor].tobytes()
    second_row = query[second].tobytes()

    for y in range(rh-h+1):
        row = reference[y+anchor].tobytes()
        start = 0
        while True:
            offset = row.find(needle, start)
            if offset < 0:
                break
            # Only full RGB pixel boundaries are candidates. Advance to the
            # next possible aligned byte, including overlapping placements.
            start = (offset//3 + 1)*3
            if result["row_matches"] >= _EXACT_ROW_MATCH_CAP:
                return {**result, "status": "cap"}
            result["row_matches"] += 1
            if offset % 3:
                continue
            x = offset//3
            if reference[y+second, x:x+w].tobytes() != second_row:
                continue
            if (result["full_checks"] >= _EXACT_FULL_CHECK_CAP
                    or result["checked_pixels"] + h*w > _EXACT_FULL_PIXEL_BUDGET):
                return {**result, "status": "cap"}
            result["full_checks"] += 1
            result["checked_pixels"] += h*w
            if np.array_equal(query, reference[y:y+h, x:x+w]):
                result["boxes"].append([x, y, x+w, y+h])
                if len(result["boxes"]) == 2:
                    return {**result, "status": "two_exact"}
    return result


def _normalize(matrix, qshape, rshape):
    # Pixel center index to normalized edge coordinates (including resize
    # center offset). Both working images share the original extent.
    qh,qw=qshape; rh,rw=rshape
    A=matrix[:,:2]
    linear=np.diag([1/rw,1/rh])@A@np.diag([qw,qh])
    trans=(matrix[:,2]+.5-A@np.array([.5,.5]))/[rw,rh]
    return np.column_stack((linear,trans))


def _load_working_image(path):
    """Pairwise operations need only working arrays and encoded dimensions."""
    ctx = load_context(str(path), max_side=_MAX_SIDE)
    ctx.pil.close()  # release the original before opening the other image
    return ctx


def _locate_loaded(q, r, *, pixel_check=_pixel_agreement, method="sift_similarity_pixel_check"):
    """The same location evidence, reusable without decoding either input again."""
    if cv2 is None or not hasattr(cv2,"SIFT_create"):
        raise RuntimeError("image location requires OpenCV with SIFT")
    result={"status":"abstain","query_size":[q.width,q.height],
            "reference_size":[r.width,r.height],
            "query_working_size":[q.gray.shape[1],q.gray.shape[0]],
            "reference_working_size":[r.gray.shape[1],r.gray.shape[0]],
            "method":method,"coordinate_frame":"encoded-image-normalized",
            "exif_applied":False}
    if q.source_frame is not None:
        result["query_source_frame"] = q.source_frame
    if r.source_frame is not None:
        result["reference_source_frame"] = r.source_frame
    def abstain(reason):
        return {**result,"reason":reason}
    if min(*q.gray.shape,*r.gray.shape)<32:
        return abstain("image_too_small")
    qpts,qd=_features(q.gray);rpts,rd=_features(r.gray)
    if qd is None or rd is None or min(len(qpts),len(rpts))<_MIN_FEATURES:
        return abstain("insufficient_features")
    matcher=cv2.BFMatcher(cv2.NORM_L2)
    rows=matcher.knnMatch(qd,rd,k=4)
    reverse={m.queryIdx:m.trainIdx for m in matcher.match(rd,qd)}
    pairs=[row[0] for row in rows if len(row)>=2
           and row[0].distance < _RATIO * row[1].distance
           and reverse.get(row[0].trainIdx)==row[0].queryIdx]
    fit,reason=_fit(pairs,qpts,rpts,q.gray.shape)
    if fit is None:
        return abstain(reason)
    pixels,reason=pixel_check(fit["matrix"],q.rgb,r.rgb)
    if pixels is None:
        return abstain(reason)
    if _alternative(rows,fit,qpts,rpts,q.gray.shape,q.rgb,r.rgb,pixel_check):
        return abstain("competing_placement")
    # Resampling can erase real pixel differences. Only native, already
    # decoded RGB arrays are valid witnesses for this separate exact check.
    if (q.rgb.shape[:2] == (q.height, q.width)
            and r.rgb.shape[:2] == (r.height, r.width)):
        exact = _exact_translation_duplicates(q.rgb, r.rgb)
        if exact["status"] == "two_exact":
            return {**abstain("exact_duplicate_placement"),
                    "exact_duplicate_boxes": exact["boxes"]}
    norm=_normalize(fit["matrix"],q.gray.shape,r.gray.shape)
    corners=np.array([[0,0],[1,0],[1,1],[0,1]],float)
    mapped=corners@norm[:,:2].T+norm[:,2]
    qxy=(fit["query"]+.5)/[q.gray.shape[1],q.gray.shape[0]]
    rxy=(fit["reference"]+.5)/[r.gray.shape[1],r.gray.shape[0]]
    # At most one actual observed correspondence per 4x4 query cell,
    # with deterministic order rather than disclosing all feature descriptors.
    witnesses={}
    for a,b in zip(qxy,rxy):
        cell=(min(3,int(a[1]*4)),min(3,int(a[0]*4)))
        if cell not in witnesses:
            witnesses[cell]={"query":[round(float(x),8) for x in a],
                             "reference":[round(float(x),8) for x in b]}
    return {**result,"status":"mapped",
            "query_to_reference":np.round(norm,10).tolist(),
            "reference_quad":np.round(mapped,8).tolist(),
            "evidence":{"inlier_count":fit["count"],"distinct_matches":fit["matches"],
                        "median_residual_reference_working_px":round(fit["median"],5),
                        "max_residual_reference_working_px":round(fit["max"],5),
                        "query_inlier_hull_fraction":round(fit["hull"],5),
                        "query_occupied_grid_cells":fit["cells"],
                        "pixels":{key:round(value,5) if isinstance(value,float) else value for key,value in pixels.items()},
                        "observed_correspondences":[witnesses[k] for k in sorted(witnesses)]}}


def locate_image(query: str | PathLike[str], reference: str | PathLike[str]) -> dict:
    """Locate a textured whole query within a reference using classical evidence.

    Only returns a normalized affine matrix when a constrained similarity fit
    and broad pixel agreement support it. Abstention means insufficient
    evidence, not proof that no shared content exists. No EXIF rotation.
    """
    if cv2 is None or not hasattr(cv2,"SIFT_create"):
        raise RuntimeError("image location requires OpenCV with SIFT")
    return _locate_loaded(_load_working_image(query), _load_working_image(reference))


def render_location(result: dict) -> str:
    """Compact human/LLM-readable geometric evidence."""
    lines=["=== IMAGE LOCATION ===",
           f"query: {result['query_size'][0]}x{result['query_size'][1]}",
           f"reference: {result['reference_size'][0]}x{result['reference_size'][1]}",
           f"status: {result['status']}"]
    for name in ("query", "reference"):
        scope = result.get(name + "_source_frame")
        if scope is not None:
            lines.append(name + " " + frame_notice(scope))
    if result["status"]!="mapped":
        lines.append("reason: "+result["reason"])
        if "exact_duplicate_boxes" in result:
            lines.append("Exact native reference RGB boxes (pixel edges): "+str(result["exact_duplicate_boxes"]))
        lines.append("Insufficient evidence; absence of shared content is not established.")
    else:
        ev=result["evidence"]
        lines.append("query corners in reference (normalized, TL TR BR BL): "+str(result["reference_quad"]))
        lines.append(f"distinct inliers: {ev['inlier_count']}/{ev['distinct_matches']}; median residual: {ev['median_residual_reference_working_px']:.3f} reference working pixels")
        lines.append(f"pixel evidence: {ev['pixels']['mean_absolute_rgb_error']:.2f} mean RGB error, {ev['pixels']['coverage']:.1%} interior sampled")
        lines.append("Local appearance correspondence; not proof of unique origin or unchanged content.")
    return "\n".join(lines)
