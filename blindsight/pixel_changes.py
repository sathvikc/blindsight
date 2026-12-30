"""Measure pixel changes at caller-asserted matching native coordinates."""
from __future__ import annotations

from contextlib import ExitStack
from os import PathLike
import struct
import zlib
from typing import Any

import numpy as np
from PIL import Image

from . import color_regions
from .context import (_png_chunk_headers, gray16_samples, has_alpha_data,
                      load_measured_source, png_sample_fields, visual_rgba)
from .crop_extraction import validate_crop

# Lossless expansion to RGB8 is supported; CMYK, high-depth and unusual
# associated-alpha modes are not implicitly converted into this contract.
_MODES = color_regions._RGB8_SOURCE_MODES
_GRAY16_MODES = {"I", "I;16", "I;16L", "I;16B", "I;16N"}
SAMPLE_MODES = ("rgb8", "gray16")
_MAX_RGB8_CROP_SOURCE_PIXELS = color_regions._MAX_RGB8_CROP_SOURCE_PIXELS


def _header_reason(image, sample_mode="rgb8", *, large_crop=False):
    reason = color_regions._native_header_reason(image,
        max_pixels=_MAX_RGB8_CROP_SOURCE_PIXELS if large_crop else None)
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
    return color_regions._native_rgb8_sample_reason(image)


def _opaque_rgb(image, size, *, box=None):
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
        visual = rgba
    else:
        visual = image
    # Opacity and decoded size are verified for the whole source, even when
    # only a small ROI is needed. Pillow still decodes the original image.
    if box is not None:
        visual = visual.crop(box)
    return np.asarray(visual.convert("RGB")), None



def _gray16_scanlines(w, h, interlace):
    """Return (row count, bytes per row including filter) for PNG/Adam7."""
    if interlace == 0:
        return [(h, 2*w + 1)]
    passes = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8),
              (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
    rows = []
    for x, y, dx, dy in passes:
        cols, count = (w-x+dx-1)//dx, (h-y+dy-1)//dy
        if cols > 0 and count > 0:
            rows.append((count, 2*cols + 1))
    return rows


def _validate_gray16_png(image):
    """Check a bounded still PNG's pixel stream before trusting decoder samples.

    Pillow may retain pixels from malformed CRC/zlib/terminal data. Validate
    container structure, exact scanline lengths and filter codes without
    reconstructing pixels or interpreting unrelated ancillary semantics.
    """
    error = "invalid grayscale PNG16: "
    fp = image.fp
    position = fp.tell()
    try:
        fp.seek(0, 2)
        end = fp.tell()
        if end > color_regions._MAX_SOURCE_BYTES:
            raise ValueError(error + "source byte cap")
        fp.seek(0)
        raw = fp.read(33)
        if (len(raw) != 33 or raw[:16] != b"\x89PNG\r\n\x1a\n\0\0\0\x0dIHDR"
                or zlib.crc32(raw[12:29]) != int.from_bytes(raw[29:], "big")):
            raise ValueError(error + "IHDR or CRC")
        w, h, depth, kind, compression, filter_mode, interlace = struct.unpack(">IIBBBBB", raw[16:29])
        if ((w, h) != image.size or depth != 16 or kind != 0 or compression or filter_mode
                or interlace not in (0, 1)):
            raise ValueError(error + "unsupported IHDR")
        rows = _gray16_scanlines(w, h, interlace)
        expected = sum(count*stride for count, stride in rows)
        stream = zlib.decompressobj()
        scanlines = bytearray()
        seen_data = data_ended = False
        for length, tag in _png_chunk_headers(fp, "gray16"):
            if (any(not (65 <= c <= 90 or 97 <= c <= 122) for c in tag)
                    or not 65 <= tag[2] <= 90):
                raise ValueError(error + "invalid chunk name")
            payload = fp.read(length)
            crc = fp.read(4)
            if len(payload) != length or len(crc) != 4 or zlib.crc32(payload, zlib.crc32(tag)) != int.from_bytes(crc, "big"):
                raise ValueError(error + "chunk CRC")
            if tag == b"tRNS":
                raise ValueError("16-bit PNG transparency keys are unsupported in gray16")
            if tag in (b"acTL", b"fcTL", b"fdAT"):
                raise ValueError(error + "animation chunk")
            if tag == b"IDAT":
                if data_ended:
                    raise ValueError(error + "nonconsecutive IDAT")
                seen_data = True
                try:
                    scanlines.extend(stream.decompress(payload, expected + 1 - len(scanlines)))
                except zlib.error as exc:
                    raise ValueError(error + "compressed pixel stream") from exc
                if len(scanlines) > expected or stream.unconsumed_tail or stream.unused_data:
                    raise ValueError(error + "pixel stream length or trailing data")
            elif tag == b"IEND":
                if length or fp.tell() != end or not seen_data or not stream.eof or len(scanlines) != expected:
                    raise ValueError(error + "incomplete stream or invalid IEND")
                offset = 0
                for count, stride in rows:
                    stop = offset + count*stride
                    if any(v > 4 for v in scanlines[offset:stop:stride]):
                        raise ValueError(error + "invalid row filter")
                    offset = stop
                return
            elif 65 <= tag[0] <= 90:
                raise ValueError(error + "unsupported critical chunk")
            elif seen_data:
                data_ended = True
    finally:
        fp.seek(position)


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
                          sample_mode: str = "rgb8",
                          channel_tolerance: int | None = None
                          ) -> dict[str, Any]:
    """Compare two equal-size opaque still rasters at identical native coordinates.

    The caller must already know these coordinates correspond. Never aligns,
    resizes, applies EXIF/profile conversion, or chooses an alpha canvas.
    Optional normalized crop edges apply to both original rasters. Source
    limits apply before cropping. Explicit RGB8 PNG/JPEG crops admit up to
    9M source pixels and 4M measured pixels; both sources are fully decoded.
    A component cap withholds boxes, not exact
    counts. Default equality compares decoded RGB8 pixels; explicit gray16
    mode compares retained unsigned grayscale PNG16 samples without reduction.
    Optional RGB8 channel_tolerance (0–254) counts a pixel only when any
    decoded channel differs by more than that integer. Below-threshold
    changes can be real; this is not perceptual or semantic equality.
    """
    if sample_mode not in SAMPLE_MODES:
        raise ValueError("sample_mode must be rgb8 or gray16")
    if channel_tolerance is not None:
        if type(channel_tolerance) is not int or not 0 <= channel_tolerance <= 254:
            raise ValueError("channel_tolerance must be an integer from 0 to 254")
        if sample_mode != "rgb8":
            raise ValueError("channel_tolerance is supported only in rgb8 sample mode")
    if crop is not None:
        crop = validate_crop(crop)
    if color_regions.cv2 is None:
        raise RuntimeError("pixel change comparison requires OpenCV")
    paths = (color_regions._native_path(first), color_regions._native_path(second))
    base = {"method": f"same_coordinate_decoded_{sample_mode}", "coordinate_frame": "decoded-image-pixel-edges",
            "exif_applied": False, "color_space": f"decoded-{sample_mode}", "connectivity": 8,
            "first_size": None, "second_size": None, "image_size": None}
    if channel_tolerance is not None:
        base["channel_tolerance"] = channel_tolerance
        if channel_tolerance:
            base["method"] = "same_coordinate_decoded_rgb8_threshold"
    names = ("first", "second")
    for name, path in zip(names, paths):
        if path.stat().st_size > color_regions._MAX_SOURCE_BYTES:
            return _abstain(base, "source_bytes_cap", name)
    with ExitStack() as first_scope, ExitStack() as second_scope:
        a = first_scope.enter_context(Image.open(paths[0]))
        b = second_scope.enter_context(Image.open(paths[1]))
        first_size, second_size = a.size, b.size
        base.update(first_size=list(first_size), second_size=list(second_size))
        # Only the matching, explicitly cropped RGB8 PNG/JPEG pair can use
        # the wider source limit. Every other pair keeps the old header cap
        # and refusal precedence, including mismatched dimensions.
        large_roi = (crop is not None and sample_mode == "rgb8" and first_size == second_size
                     and first_size[0]*first_size[1] > color_regions._MAX_PIXELS
                     and a.format in ("PNG", "JPEG") and b.format in ("PNG", "JPEG"))
        for name, image in zip(names, (a, b)):
            reason = _header_reason(image, sample_mode, large_crop=large_roi)
            if reason is not None:
                return _abstain(base, reason, name)
        if first_size != second_size:
            return _abstain(base, "different_dimensions")
        w, h = first_size
        box = color_regions._crop_box(crop, w, h) if crop is not None else None
        if large_roi:
            x0, y0, x1, y1 = box
            if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
                raise ValueError("crop box lies outside native source bounds")
            if (x1-x0)*(y1-y0) > color_regions._MAX_PIXELS:
                return _abstain(base, "crop_cap")
        if sample_mode == "gray16":
            for image in (a, b):
                _validate_gray16_png(image)
        load = _opaque_gray16 if sample_mode == "gray16" else _opaque_rgb
        options = {"box": box} if large_roi else {}
        left, reason = load(a, first_size, **options)
        if reason is not None:
            return _abstain(base, reason, "first")
        if large_roi:
            # Pillow 10 cannot exit a PNG context after close() has
            # invalidated its file handle. Exit first, then release the
            # decoded pixel core before loading the other source.
            first_scope.close()
            a.close()
        right, reason = load(b, second_size, **options)
        if reason is not None:
            return _abstain(base, reason, "second")
        if large_roi:
            second_scope.close()
            b.close()
        if box is not None:
            if not large_roi:
                x0, y0, x1, y1 = box
                left, right = left[y0:y1, x0:x1], right[y0:y1, x0:x1]
            base["coordinate_frame"] = "crop-local-decoded-image-pixel-edges"
            base["region"] = {"original_width": w, "original_height": h, "box_pixels": list(box)}
        base["image_size"] = [left.shape[1], left.shape[0]]
        if channel_tolerance:
            # Native unsigned RGB8 absolute differences; inRange includes
            # both endpoints, so inversion implements any delta > tolerance.
            difference = color_regions.cv2.absdiff(left, right)
            uniform = (channel_tolerance,) * 3
            mask = color_regions.cv2.inRange(difference, (0, 0, 0), uniform)
            color_regions.cv2.bitwise_not(mask, dst=mask)
            del difference
        else:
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
    tolerance = result.get("channel_tolerance")
    lines = ["=== PIXEL CHANGES ABOVE CHANNEL TOLERANCE ===" if tolerance else "=== EXACT PIXEL CHANGES ===",
             "Same native coordinates supplied by caller; no alignment."]
    if tolerance is not None:
        lines.append(f"Channel tolerance {tolerance}: any decoded RGB8 channel difference > {tolerance}.")
    if result["status"] == "abstain":
        source = result.get("reason_source")
        lines.append(f"Not measured: {result['reason']}" + (f" ({source} image)" if source else ""))
        if result["reason"] == "crop_cap":
            lines.append("Choose a smaller region (at most 4,000,000 native pixels).")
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
        if tolerance:
            lines.append("Differences at or below tolerance are not counted; zero does not establish equality.")
    return "\n".join(lines)
