"""Exact pixel changes at caller-asserted matching native coordinates."""
from __future__ import annotations

from os import PathLike
from typing import Any

import numpy as np
from PIL import Image

from . import color_regions
from .context import gray16_samples, has_alpha_data, load_measured_source, png_sample_fields, visual_rgba
from .crop_extraction import validate_crop

# Lossless expansion to RGB8 is supported; CMYK, high-depth and unusual
# associated-alpha modes are not implicitly converted into this contract.
_MODES = {"1", "L", "LA", "P", "RGB", "RGBA"}
_GRAY16_MODES = {"I", "I;16", "I;16L", "I;16B", "I;16N"}
SAMPLE_MODES = ("rgb8", "gray16")


def _header_reason(image, sample_mode="rgb8"):
    reason = color_regions._native_header_reason(image)
    if reason is not None:
        return reason
    if sample_mode == "gray16":
        if image.format != "PNG":
            return "unsupported_format"
        if png_sample_fields(image, purpose="sample depth") != (16, 0):
            return "unsupported_sample_depth"
        if image.mode not in _GRAY16_MODES:
            return "unsupported_mode"
        return None
    if image.format == "PNG":
        depth, color_type = png_sample_fields(image, purpose="sample depth")
        allowed = {0: (1, 2, 4, 8), 2: (8,), 3: (1, 2, 4, 8), 4: (8,), 6: (8,)}
        if depth not in allowed.get(color_type, ()):
            return "unsupported_sample_depth"
    if image.format == "JPEG" and getattr(image, "bits", None) != 8:
        return "unsupported_sample_depth"
    if image.mode not in _MODES:
        return "unsupported_mode"
    return None


def _opaque_rgb(image, size):
    gray_key, _, frame_scope = load_measured_source(image, coordinate_frame="native")
    if frame_scope is not None:
        return None, "animated_image"
    if image.size != size:
        return None, "decoded_size_changed"
    if image.mode not in _MODES:
        return None, "unsupported_mode"
    if has_alpha_data(image):
        rgba = visual_rgba(image, gray_key)
        if rgba.getchannel("A").getextrema() != (255, 255):
            return None, "nonopaque_image"
        return np.asarray(rgba.convert("RGB")), None
    return np.asarray(image.convert("RGB")), None


def _opaque_gray16(image, size):
    _, _, frame_scope = load_measured_source(image, coordinate_frame="native")
    if frame_scope is not None:
        return None, "animated_image"
    if image.size != size:
        return None, "decoded_size_changed"
    if image.mode not in _GRAY16_MODES:
        return None, "unsupported_mode"
    if has_alpha_data(image):
        return None, "nonopaque_image"
    return gray16_samples(image), None


def _abstain(base, reason, source=None):
    return {**base, "status": "abstain", "reason": reason,
            **({"reason_source": source} if source is not None else {}),
            "changed_pixels": None, "changed_fraction": None, "components": None,
            "regions_complete": False, "regions": []}


def compare_pixel_changes(first: str | PathLike[str], second: str | PathLike[str], *,
                          crop: tuple[float, float, float, float] | list[float] | None = None,
                          sample_mode: str = "rgb8"
                          ) -> dict[str, Any]:
    """Compare two equal-size opaque still rasters at identical native coordinates.

    The caller must already know these coordinates correspond. Never aligns,
    resizes, applies EXIF/profile conversion, or chooses an alpha canvas.
    Optional normalized crop edges apply to both original rasters. Source
    limits apply before cropping. A component cap withholds boxes, not exact
    counts. Default equality compares decoded RGB8 pixels; explicit gray16
    mode compares retained unsigned grayscale PNG16 samples without reduction.
    """
    if sample_mode not in SAMPLE_MODES:
        raise ValueError("sample_mode must be rgb8 or gray16")
    if crop is not None:
        crop = validate_crop(crop)
    if color_regions.cv2 is None:
        raise RuntimeError("pixel change comparison requires OpenCV")
    paths = (color_regions._native_path(first), color_regions._native_path(second))
    base = {"method": f"same_coordinate_decoded_{sample_mode}", "coordinate_frame": "decoded-image-pixel-edges",
            "exif_applied": False, "color_space": f"decoded-{sample_mode}", "connectivity": 8,
            "first_size": None, "second_size": None, "image_size": None}
    names = ("first", "second")
    for name, path in zip(names, paths):
        if path.stat().st_size > color_regions._MAX_SOURCE_BYTES:
            return _abstain(base, "source_bytes_cap", name)
    with Image.open(paths[0]) as a, Image.open(paths[1]) as b:
        first_size, second_size = a.size, b.size
        base.update(first_size=list(first_size), second_size=list(second_size))
        for name, image in zip(names, (a, b)):
            reason = _header_reason(image, sample_mode)
            if reason is not None:
                return _abstain(base, reason, name)
        if first_size != second_size:
            return _abstain(base, "different_dimensions")
        w, h = first_size
        box = color_regions._crop_box(crop, w, h) if crop is not None else None
        load = _opaque_gray16 if sample_mode == "gray16" else _opaque_rgb
        left, reason = load(a, first_size)
        if reason is not None:
            return _abstain(base, reason, "first")
        right, reason = load(b, second_size)
        if reason is not None:
            return _abstain(base, reason, "second")
        if box is not None:
            x0, y0, x1, y1 = box
            left, right = left[y0:y1, x0:x1], right[y0:y1, x0:x1]
            base["coordinate_frame"] = "crop-local-decoded-image-pixel-edges"
            base["region"] = {"original_width": w, "original_height": h, "box_pixels": list(box)}
        base["image_size"] = [left.shape[1], left.shape[0]]
        changed = left != right
        mask = (changed if sample_mode == "gray16" else np.any(changed, axis=2)).astype(np.uint8)
        measured = color_regions._measure_mask(mask, 1)
    cap = measured["status"] == "component_cap"
    return {**base, "status": "component_cap" if cap else "compared",
            **({"reason": "too_many_components"} if cap else {}),
            "changed_pixels": measured["matched_pixels"], "changed_fraction": measured["matched_fraction"],
            "components": measured["components"], "regions_complete": measured["regions_complete"],
            "regions": measured["regions"]}


def render_pixel_changes(result: dict[str, Any]) -> str:
    lines = ["=== EXACT PIXEL CHANGES ===", "Same native coordinates supplied by caller; no alignment."]
    if result["status"] == "abstain":
        source = result.get("reason_source")
        lines.append(f"Not measured: {result['reason']}" + (f" ({source} image)" if source else ""))
    else:
        w, h = result["image_size"]
        lines.append(f"Measured {w}x{h}: {result['changed_pixels']} changed pixels ({result['changed_fraction']:.2%}), {result['components']} components")
        if "region" in result:
            lines.append(f"Original pixel crop: {result['region']['box_pixels']}; boxes below are crop-local.")
        if not result["regions_complete"]:
            lines.append("Component cap: exact counts retained; no boxes returned.")
        else:
            for region in result["regions"]:
                lines.append(f"  pixels {region['box_pixels']}: {region['pixels']} changed pixels")
    if result["color_space"] == "decoded-gray16":
        lines.append("Decoded opaque unsigned grayscale PNG16 sample evidence only; not physical intensity, encoded-byte equality, alignment, or semantic change.")
    else:
        lines.append("Decoded opaque RGB8 evidence only; not encoded-byte equality, alignment, or semantic change.")
    return "\n".join(lines)
