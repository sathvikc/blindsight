"""Explicit native raster color evidence; not a semantic object or chart parser."""
from __future__ import annotations

import re
from os import PathLike
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .animation import animation_abstention_reason
from .context import gray16_png_rgb, has_alpha_data, load_measured_source, visual_rgba
from .crop_extraction import SourceError, resolve_crop_box, validate_crop

try:
    import cv2
except ImportError:  # preserve other descriptors when OpenCV is unavailable
    cv2 = None

_MAX_SIDE = 4096
_MAX_PIXELS = 4_000_000
_MAX_SOURCE_BYTES = 32 * 1024 * 1024
_MAX_REGIONS = 128
_FORMATS = {"PNG", "JPEG", "GIF", "WEBP"}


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
    h, w = rgb.shape[:2]
    lower = tuple(max(0, c - tolerance) for c in color)
    upper = tuple(min(255, c + tolerance) for c in color)
    mask = cv2.inRange(rgb, lower, upper)
    n, labels = cv2.connectedComponentsWithAlgorithm(mask, 8, cv2.CV_32S, cv2.CCL_SAUF)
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
    to the rounded pixel box. Original source limits still apply.
    """
    color, channels = _options(color, tolerance, min_pixels)
    if crop is not None:
        crop = validate_crop(crop)
    if cv2 is None:
        raise RuntimeError("color-region query requires OpenCV")
    file = Path(source)
    if not file.is_file():
        if not file.exists():
            raise FileNotFoundError(file)
        raise ValueError("source must be an existing regular local image file")
    base = {"color": color, "tolerance": tolerance, "min_pixels": min_pixels,
            "connectivity": 8, "color_space": "decoded-rgb8",
            "alpha_canvas": "#ffffff", "coordinate_frame": "decoded-image-pixel-edges",
            "exif_applied": False, "image_size": None}
    if file.stat().st_size > _MAX_SOURCE_BYTES:
        return {**base, **_abstain("source_bytes_cap")}
    with Image.open(file) as im:
        w, h = im.size
        base["image_size"] = [w, h]
        if im.format not in _FORMATS:
            return {**base, **_abstain("unsupported_format")}
        if max(w, h) > _MAX_SIDE or w*h > _MAX_PIXELS:
            return {**base, **_abstain("input_cap")}
        reason = animation_abstention_reason(im)
        if reason is not None:
            return {**base, **_abstain(reason)}
        gray_key, _, frame_scope = load_measured_source(im, coordinate_frame="native")
        if frame_scope is not None:
            return {**base, **_abstain("animated_image")}
        if im.size != (w, h):
            return {**base, **_abstain("decoded_size_changed")}
        if has_alpha_data(im):
            rgba = visual_rgba(im, gray_key)
            visual = Image.new("RGB", im.size, "white")
            visual.paste(rgba, mask=rgba.getchannel("A"))
        else:
            # Match the established native opaque grayscale PNG16 proxy.
            # The size, transparency-key and still-frame checks ran above.
            visual = gray16_png_rgb(im)
            if visual is None:
                visual = im.convert("RGB")
        rgb = np.asarray(visual)
        if crop is not None:
            try:
                box = resolve_crop_box(crop, w, h, min_side=1)
            except SourceError as exc:
                raise ValueError(str(exc)) from None
            x0, y0, x1, y1 = box
            rgb = rgb[y0:y1, x0:x1]
            base["image_size"] = [x1-x0, y1-y0]
            base["coordinate_frame"] = "crop-local-decoded-image-pixel-edges"
            base["region"] = {"original_width": w, "original_height": h,
                              "box_pixels": list(box)}
        result = _measure(rgb, channels, tolerance, min_pixels)
    return {**base, **result}


def render_color_regions(result: dict[str, Any]) -> str:
    lines = ["=== COLOR PIXEL EVIDENCE ===",
             f"color: {result['color']}; maximum channel difference: {result['tolerance']}",
             f"status: {result['status']}"]
    if result["status"] == "abstain":
        lines.append("reason: " + result["reason"])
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
