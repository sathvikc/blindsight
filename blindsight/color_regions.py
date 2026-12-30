"""Explicit native raster color evidence; not a semantic object or chart parser."""
from __future__ import annotations

import re
from os import PathLike
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, JpegImagePlugin, PngImagePlugin

from .animation import animation_abstention_reason
from .context import gray16_png_rgb, has_alpha_data, load_measured_source, png_sample_fields, visual_rgba
from .crop_extraction import SourceError, resolve_crop_box, validate_crop

try:
    import cv2
except ImportError:  # preserve other descriptors when OpenCV is unavailable
    cv2 = None

_MAX_SIDE = 4096
_MAX_PIXELS = 4_000_000
_MAX_RGB8_CROP_SOURCE_PIXELS = 9_000_000
_MAX_SOURCE_BYTES = 32 * 1024 * 1024
_MAX_REGIONS = 128
_MAX_BATCH_QUERIES = 8
_MAX_BATCH_PIXELS = 8_000_000
_FORMATS = {"PNG", "JPEG", "GIF", "WEBP"}
_RGB8_SOURCE_MODES = {"1", "L", "LA", "P", "RGB", "RGBA"}


def _options(color: str, tolerance: int, min_pixels: int) -> tuple[str, tuple[int, int, int]]:
    if not isinstance(color, str) or re.fullmatch(r"#[0-9a-fA-F]{6}", color) is None:
        raise ValueError("color must be #RRGGBB")
    if type(tolerance) is not int or not 0 <= tolerance <= 255:
        raise ValueError("tolerance must be an integer from 0 to 255")
    if type(min_pixels) is not int or not 1 <= min_pixels <= _MAX_PIXELS:
        raise ValueError(f"min_pixels must be an integer from 1 to {_MAX_PIXELS}")
    return color.lower(), tuple(int(color[i:i+2], 16) for i in (1, 3, 5))


def _abstain(reason: str) -> dict[str, Any]:
    return {"status": "abstain", "reason": reason, "matched_pixels": None,
            "matched_fraction": None, "components": None, "eligible_components": None,
            "regions_complete": False, "regions": []}


def _measure(rgb: np.ndarray, color: tuple[int, int, int], tolerance: int,
             min_pixels: int) -> dict[str, Any]:
    return _measure_mask(_color_mask(rgb, color, tolerance), min_pixels)


def _color_mask(rgb: np.ndarray, color: tuple[int, int, int], tolerance: int) -> np.ndarray:
    lower = tuple(max(0, c - tolerance) for c in color)
    upper = tuple(min(255, c + tolerance) for c in color)
    return cv2.inRange(rgb, lower, upper)


def _label_mask(mask: np.ndarray):
    return cv2.connectedComponentsWithAlgorithm(mask, 8, cv2.CV_32S, cv2.CCL_SAUF)


def _measure_mask(mask: np.ndarray, min_pixels: int) -> dict[str, Any]:
    """Count foreground pixels and bounded eight-connected component geometry."""
    h, w = mask.shape
    n, labels = _label_mask(mask)
    # Count every label, including those too small for the requested list.
    # Avoid per-label centroid/statistics allocations from a parallel CCL.
    counts = np.bincount(labels.ravel(), minlength=n)
    eligible = np.flatnonzero(counts[1:] >= min_pixels) + 1
    pixels = int(counts[1:].sum())
    base = {"matched_pixels": pixels, "matched_fraction": pixels / (w * h),
            "components": n - 1, "eligible_components": int(eligible.size)}
    if eligible.size > _MAX_REGIONS:
        return {**base, "status": "component_cap", "reason": "too_many_eligible_components",
                "regions_complete": False, "regions": []}
    if not eligible.size:
        return {**base, "status": "measured" if pixels else "no_match",
                "regions_complete": True, "regions": []}

    # Calculate bounding boxes only for eligible components. A compact
    # lookup and bounded row slabs avoid repeated whole-image scans and
    # per-component full-raster boolean arrays.
    lut = np.zeros(n, dtype=np.int32)
    lut[eligible] = np.arange(1, eligible.size + 1, dtype=np.int32)
    left = np.full(eligible.size, w, dtype=np.int32)
    top = np.full(eligible.size, h, dtype=np.int32)
    right = np.zeros(eligible.size, dtype=np.int32)
    bottom = np.zeros(eligible.size, dtype=np.int32)
    for y0 in range(0, h, 128):
        slab = lut[labels[y0:y0+128]]
        yy, xx = np.nonzero(slab)
        ids = slab[yy, xx] - 1
        np.minimum.at(left, ids, xx)
        np.minimum.at(top, ids, yy+y0)
        np.maximum.at(right, ids, xx+1)
        np.maximum.at(bottom, ids, yy+y0+1)

    regions = []
    for i, label in enumerate(eligible):
        x0, y0, x1, y1 = (int(a[i]) for a in (left, top, right, bottom))
        regions.append({"box_pixels": [x0, y0, x1, y1], "pixels": int(counts[label]),
                        "bbox": [x0/w, y0/h, x1/w, y1/h]})
    regions.sort(key=lambda r: (r["box_pixels"][1], r["box_pixels"][0],
                                r["box_pixels"][3], r["box_pixels"][2], r["pixels"]))
    return {**base, "status": "measured", "regions_complete": True, "regions": regions}


def _query_base(color, tolerance, min_pixels):
    return {"color": color, "tolerance": tolerance, "min_pixels": min_pixels,
            "connectivity": 8, "color_space": "decoded-rgb8",
            "alpha_canvas": "#ffffff", "coordinate_frame": "decoded-image-pixel-edges",
            "exif_applied": False, "image_size": None}


def _crop_box(crop, w, h):
    try:
        return resolve_crop_box(crop, w, h, min_side=1)
    except SourceError as exc:
        raise ValueError(str(exc)) from None


def _native_path(source):
    file = Path(source)
    if not file.is_file():
        if not file.exists():
            raise FileNotFoundError(file)
        raise ValueError("source must be an existing regular local image file")
    return file


def _native_header_reason(image, *, max_pixels=None):
    if image.format not in _FORMATS:
        return "unsupported_format"
    w, h = image.size
    limit = _MAX_PIXELS if max_pixels is None else max_pixels
    if max(w, h) > _MAX_SIDE or w*h > limit:
        return "input_cap"
    return animation_abstention_reason(image)


def _native_rgb8_sample_reason(image):
    """Check lossless-to-RGB8 native samples without deciding alpha policy."""
    if image.format == "PNG":
        depth, color_type = png_sample_fields(image, purpose="sample depth")
        allowed = {0: (1, 2, 4, 8), 2: (8,), 3: (1, 2, 4, 8), 4: (8,), 6: (8,)}
        if depth not in allowed.get(color_type, ()):
            return "unsupported_sample_depth"
    if image.format == "JPEG" and getattr(image, "bits", None) != 8:
        return "unsupported_sample_depth"
    if image.mode not in _RGB8_SOURCE_MODES:
        return "unsupported_mode"
    return None


def _large_crop_rgb(image, box, gray_key, alpha):
    """Copy one independent RGB8 ROI using the existing white matte."""
    local = image.crop(box)
    if alpha:
        rgba = visual_rgba(local, gray_key)
        visual = Image.new("RGB", local.size, "white")
        visual.paste(rgba, mask=rgba.getchannel("A"))
    else:
        visual = local if local.mode == "RGB" else local.convert("RGB")
    return np.asarray(visual)


def _large_crop_arrays(image, size, crops, *, batch):
    """Decode/validate one bounded original, retain only requested RGB8 ROIs."""
    if getattr(image, "custom_mimetype", None) == "image/apng":
        return size, None, "animated_image", None
    reason = _native_rgb8_sample_reason(image)
    if reason is not None:
        return size, None, reason, None
    w, h = size
    boxes = [_crop_box(crop, w, h) for crop in crops]
    areas = []
    for x0, y0, x1, y1 in boxes:
        if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
            raise ValueError("crop box lies outside native source bounds")
        areas.append((x1-x0)*(y1-y0))
    if any(area > _MAX_PIXELS for area in areas):
        return size, None, "crop_cap", None
    # Count requested visits, not distinct boxes: repeated queries cost work.
    if sum(areas) > _MAX_BATCH_PIXELS:
        raise ValueError(f"batch exceeds {_MAX_BATCH_PIXELS} measured pixels")
    gray_key, _, frame_scope = load_measured_source(image, coordinate_frame="native")
    if frame_scope is not None:
        return size, None, "animated_image", None
    if image.size != size:
        return size, None, "decoded_size_changed", None
    if image.mode not in _RGB8_SOURCE_MODES:
        return size, None, "unsupported_mode", None
    alpha = has_alpha_data(image)
    arrays = {}
    # Full-source metadata/decoder checks already ran. White matte is
    # pointwise, so a fresh crop can be composited without a full RGB copy.
    # Pillow's array interface snapshots bytes independent of the decoder.
    for box in dict.fromkeys(boxes):
        arrays[box] = _large_crop_rgb(image, box, gray_key, alpha)
    return size, arrays, None, boxes if batch else boxes[0]


def _crop_view(rgb, box):
    if isinstance(rgb, dict):
        return rgb[box]
    x0, y0, x1, y1 = box
    return rgb[y0:y1, x0:x1]


def _load_native_rgb(source, *, batch_crops=None, preflight=None, large_crop=None):
    """One source snapshot; preflight batch geometry before loading pixels.

    Return dimensions, a native RGB array (or bounded large-source ROI
    arrays), abstention reason and preflighted geometry. Ordinary single
    queries still resolve their crop after decoding.
    """
    if cv2 is None:
        raise RuntimeError("color-region query requires OpenCV")
    file = _native_path(source)
    if file.stat().st_size > _MAX_SOURCE_BYTES:
        return None, None, "source_bytes_cap", None
    large_source = None
    try:
        with Image.open(file) as im:
            w, h = size = im.size
            crops = batch_crops if batch_crops is not None else [large_crop] if large_crop is not None else []
            large_roi = (w*h > _MAX_PIXELS and bool(crops) and all(crop is not None for crop in crops)
                         and type(im) in (JpegImagePlugin.JpegImageFile, PngImagePlugin.PngImageFile))
            reason = _native_header_reason(im, max_pixels=_MAX_RGB8_CROP_SOURCE_PIXELS if large_roi else None)
            if reason is not None:
                return size, None, reason, None
            if large_roi:
                large_source = im
                return _large_crop_arrays(im, size, crops, batch=batch_crops is not None)
            boxes = None
            if batch_crops is not None:
                boxes = [_crop_box(crop, w, h) if crop is not None else None
                         for crop in batch_crops]
                area = sum(w*h if box is None else (box[2]-box[0])*(box[3]-box[1])
                           for box in boxes)
                if area > _MAX_BATCH_PIXELS:
                    raise ValueError(f"batch exceeds {_MAX_BATCH_PIXELS} measured pixels")
            elif preflight is not None:
                boxes = preflight(w, h)
            gray_key, _, frame_scope = load_measured_source(im, coordinate_frame="native")
            if frame_scope is not None:
                return size, None, "animated_image", None
            if im.size != size:
                return size, None, "decoded_size_changed", None
            if has_alpha_data(im):
                rgba = visual_rgba(im, gray_key)
                visual = Image.new("RGB", im.size, "white")
                visual.paste(rgba, mask=rgba.getchannel("A"))
            else:
                # Match the established native opaque grayscale PNG16 proxy.
                visual = gray16_png_rgb(im)
                if visual is None:
                    visual = im.convert("RGB")
            return size, np.asarray(visual), None, boxes
    finally:
        # Pillow's context exits before the explicit close of the decoded
        # pixel core. Older Pillow closes its file twice if close() precedes
        # __exit__. No source pixels remain during large ROI measurement.
        if large_source is not None:
            large_source.close()


def _query_result(base, channels, size, rgb, reason, box):
    base["image_size"] = list(size) if size is not None else None
    if reason is not None:
        return {**base, **_abstain(reason)}
    if box is not None:
        w, h = size
        x0, y0, x1, y1 = box
        rgb = _crop_view(rgb, box)
        base["image_size"] = [x1-x0, y1-y0]
        base["coordinate_frame"] = "crop-local-decoded-image-pixel-edges"
        base["region"] = {"original_width": w, "original_height": h,
                          "box_pixels": list(box)}
    return {**base, **_measure(rgb, channels, base["tolerance"], base["min_pixels"])}


def measure_color_regions(source: str | PathLike[str], color: str, *,
                          tolerance: int = 0, min_pixels: int = 1,
                          crop: tuple[float, float, float, float] | list[float] | None = None
                          ) -> dict[str, Any]:
    """Count matching decoded RGB pixels and list their 8-connected regions.

    Local still PNG/JPEG/GIF/WebP only; transparent pixels are composited on
    white. No profile conversion, EXIF transform or resampling. Tolerance is
    inclusive maximum per-channel difference. Components are pixel sets, not
    objects. Min size filters only the list; a cap withholds every box but
    retains exact occupancy and component counts. Optional crop edges are
    normalized to the native decoded source; geometry and fraction are local
    to the rounded pixel box. Explicit native RGB8 PNG/JPEG crops can use
    originals up to 9M pixels and at most 4M measured pixels. Full originals
    still decode and other source limits remain unchanged.
    """
    color, channels = _options(color, tolerance, min_pixels)
    if crop is not None:
        crop = validate_crop(crop)
    size, rgb, reason, box = _load_native_rgb(source, large_crop=crop)
    if box is None and reason is None and crop is not None:
        box = _crop_box(crop, *size)
    return _query_result(_query_base(color, tolerance, min_pixels), channels,
                         size, rgb, reason, box)


def _prepare_batch(queries):
    if type(queries) is not list or not 1 <= len(queries) <= _MAX_BATCH_QUERIES:
        raise ValueError(f"queries must be a list of 1 to {_MAX_BATCH_QUERIES} query objects")
    plans = []
    for i, query in enumerate(queries, start=1):
        if type(query) is not dict or set(query) - {"color", "tolerance", "min_pixels", "crop"}:
            raise ValueError(f"query {i} must be an object with color, optional tolerance, min_pixels and crop")
        tolerance, minimum = query.get("tolerance", 0), query.get("min_pixels", 1)
        try:
            color, channels = _options(query.get("color"), tolerance, minimum)
            crop = validate_crop(query["crop"]) if "crop" in query else None
        except ValueError as exc:
            raise ValueError(f"query {i}: {exc}") from None
        plans.append((_query_base(color, tolerance, minimum), channels, crop))
    return plans


def measure_color_regions_batch(source: str | PathLike[str],
                                queries: list[dict[str, Any]]) -> dict[str, Any]:
    """Measure 1–8 ordered native color queries on one decoded still raster.

    Omit optional fields to use the single-query defaults. Aggregate work
    is limited to eight million measured pixel visits (overlap counts
    again). A larger eligible PNG/JPEG source requires every query to have
    an explicit crop of at most 4M pixels. A source abstention is returned
    for each query; invalid options or other errors return no partial batch.
    No source data is cached between calls.
    """
    plans = _prepare_batch(queries)
    size, rgb, reason, boxes = _load_native_rgb(source, batch_crops=[p[2] for p in plans])
    if boxes is None:
        boxes = [None] * len(plans)
    results = [_query_result(base, channels, size, rgb, reason, box)
               for (base, channels, _), box in zip(plans, boxes)]
    return {"results": results}


def render_color_regions(result: dict[str, Any]) -> str:
    lines = ["=== COLOR PIXEL EVIDENCE ===",
             f"color: {result['color']}; maximum channel difference: {result['tolerance']}",
             f"status: {result['status']}"]
    if result["status"] == "abstain":
        lines.append("reason: " + result["reason"])
        if result["reason"] == "crop_cap":
            lines.append("Choose a smaller region of at most 4,000,000 pixels.")
    else:
        if "region" in result:
            region = result["region"]
            lines.append(f"native source: {region['original_width']}x{region['original_height']}; "
                         f"crop pixels: {region['box_pixels']}; region boxes are crop-local")
        w, h = result["image_size"]
        lines += [f"image: {w}x{h}; matched pixels: {result['matched_pixels']}/{w*h} "
                  f"({result['matched_fraction']:.2%})",
                  f"8-connected components: {result['components']}; "
                  f"at least {result['min_pixels']} pixels: {result['eligible_components']}"]
        if not result["regions_complete"]:
            lines.append("Region list withheld: too many eligible components (limit 128).")
        for r in result["regions"]:
            lines.append(f"  pixels {r['box_pixels']}: {r['pixels']} matching pixels")
    lines.append("Decoded RGB8 on white for transparency. Pixel evidence only; not object counts or chart values.")
    return "\n".join(lines)


def render_color_regions_batch(result: dict[str, Any]) -> str:
    return "\n\n".join(f"Query {i}\n{render_color_regions(item)}"
                       for i, item in enumerate(result["results"], start=1))
