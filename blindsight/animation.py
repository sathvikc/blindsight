"""Bounded decoder-frame selection and frame-scope metadata for raster animation."""

from __future__ import annotations

import math
import os
from typing import Any

from PIL import Image

MAX_FRAME_INDEX = 31
MAX_FRAME_WORK_PIXELS = 32_000_000
MAX_SELECTED_SOURCE_BYTES = 16 * 1024 * 1024
MAX_GIF_PROBE_BYTES = 4 * 1024 * 1024


def check_frame_request(path, index: int) -> None:
    if type(index) is not int or not 0 <= index <= MAX_FRAME_INDEX:
        raise ValueError(f"frame_index must be an integer from 0 to {MAX_FRAME_INDEX}")
    if index and os.path.getsize(path) > MAX_SELECTED_SOURCE_BYTES:
        raise ValueError(f"selected-frame source exceeds {MAX_SELECTED_SOURCE_BYTES} bytes")


def _gif_header_status(data: bytes) -> str:
    """Find a second image header or a trailer, without decoding LZW data.

    The caller supplies a bounded prefix. A malformed/truncated prefix or
    missing trailer cannot establish that the source has only one frame.
    """
    if len(data) < 13 or data[:6] not in (b"GIF87a", b"GIF89a"):
        return "unknown"
    pos = 13 + (3 * (2 ** ((data[10] & 7) + 1)) if data[10] & 128 else 0)
    seen = False

    def skip_blocks(start):
        while start < len(data):
            count = data[start]
            start += 1
            if count == 0:
                return start
            start += count
        return None

    while pos < len(data):
        marker = data[pos]
        pos += 1
        if marker == 0x3B:
            return "still" if seen else "unknown"
        if marker == 0x21:
            if pos >= len(data):
                return "unknown"
            pos = skip_blocks(pos + 1)  # extension label, then sized sub-blocks
        elif marker == 0x2C:
            if pos + 9 > len(data):
                return "unknown"
            # A second image descriptor is enough evidence of multiple frame
            # headers; this does not certify the second compressed image.
            if seen:
                return "animated"
            seen = True
            packed = data[pos + 8]
            pos += 9
            if packed & 128:
                pos += 3 * (2 ** ((packed & 7) + 1))
            if pos >= len(data):
                return "unknown"
            pos = skip_blocks(pos + 1)  # LZW minimum code size then image data
        else:
            return "unknown"
        if pos is None:
            return "unknown"
    return "unknown"


def gif_animation_status(image: Image.Image) -> str:
    """Inspect at most a prefix of the open GIF, restoring decoder position."""
    fp = getattr(image, "fp", None)
    if fp is None:
        return "unknown"
    try:
        position = fp.tell()
        try:
            fp.seek(0)
            data = fp.read(MAX_GIF_PROBE_BYTES)
        finally:
            fp.seek(position)
    except (OSError, ValueError, AttributeError):
        return "unknown"
    return _gif_header_status(data)


def animation_abstention_reason(image: Image.Image) -> str | None:
    """Still-only pairwise searches need positive single-frame evidence."""
    if image.format == "GIF":
        status = gif_animation_status(image)
        return {"animated": "animated_image", "unknown": "animation_status_unknown"}.get(status)
    if getattr(image, "n_frames", 1) != 1:
        return "animated_image"
    return None


def prepare_frame(image: Image.Image, index: int = 0) -> dict[str, Any] | None:
    """Bound and select the measured decoder frame; do not scan all frames."""
    fmt = image.format
    if index and fmt not in ("GIF", "WEBP", "AVIF"):
        if fmt == "PNG" and (getattr(image, "is_animated", False)
                             or getattr(image, "custom_mimetype", None) == "image/apng"):
            raise ValueError("later APNG frames require the strict selected-frame loader")
        raise ValueError("later frame selection supports GIF, WebP, AVIF and strict APNG only")
    if index:
        w, h = image.size
        if w * h * (index + 1) > MAX_FRAME_WORK_PIXELS:
            raise ValueError("selected-frame cumulative canvas pixel cap exceeded")

    poster = False
    count = None
    if fmt == "GIF":
        status = gif_animation_status(image)
        if not index and status == "still":
            return None
        label = "GIF"
        loop_kind = "gif-netscape-loop-field"
    elif fmt == "WEBP":
        count = image.n_frames
        if count == 1 and not index:
            return None
        status = "animated" if count > 1 else "still"
        label = "WebP"
        loop_kind = "webp-loop-count"
    elif fmt == "AVIF":
        # Pillow sets the count when opening the file, before loading frame zero.
        count = image.n_frames
        if index and (type(count) is not int or index >= count):
            raise ValueError(f"frame_index {index} is outside the available sequence")
        if count <= 1:
            return None
        status = "animated"
        label = "AVIF"
        loop_kind = "unavailable"
    elif fmt == "PNG" and (getattr(image, "is_animated", False)
                            or getattr(image, "custom_mimetype", None) == "image/apng"):
        count = image.n_frames
        poster = bool(getattr(image, "default_image", False))
        status = "animated" if count > 1 else "single-frame-animation"
        label = "APNG"
        loop_kind = "apng-num-plays"
    else:
        return None

    if index:
        size = image.size
        try:
            # GIF may decode earlier frames to satisfy a seek. Check each
            # intermediate canvas before asking for the next frame.
            if fmt == "GIF":
                for step in range(1, index + 1):
                    image.seek(step)
                    if image.size != size:
                        raise ValueError("animation canvas changed during frame selection")
            else:
                image.seek(index)
            if image.tell() != index:
                raise ValueError("decoder did not select the requested frame")
        except EOFError as exc:
            raise ValueError(f"frame_index {index} is outside the available sequence") from exc
        if image.size != size:
            raise ValueError("animation canvas changed during frame selection")
        status = "animated"

    role = "default-image" if poster and index == 0 else "unknown" if status == "unknown" else "animation-frame"
    return {
        "format": label,
        "animation_status": status,
        "decoder_frame_index": index,
        "animation_frame_index": index - int(poster) if role == "animation-frame" else None,
        "frame_role": role,
        "has_default_image": poster,
        "decoder_frame_count": count,
        "duration_ms": None,
        "loop_field": None,
        "loop_field_kind": loop_kind,
    }


def finish_frame(image: Image.Image, scope: dict[str, Any] | None) -> dict[str, Any] | None:
    """Read only the requested loaded frame's decoder-reported timing fields."""
    if scope is None:
        return None
    delay = image.info.get("duration")
    if (scope["frame_role"] != "default-image" and type(delay) in (int, float)
            and 0 <= delay <= 2**31 and math.isfinite(delay)):
        scope["duration_ms"] = delay
    loops = image.info.get("loop")
    if scope["loop_field_kind"] != "unavailable" and type(loops) is int and 0 <= loops <= 2**32 - 1:
        scope["loop_field"] = loops
    return scope


def frame_notice(scope: dict[str, Any]) -> str:
    role = scope["frame_role"]
    label = f"{scope['format']} decoder index {scope['decoder_frame_index']}"
    if role == "default-image":
        label += " (APNG fallback image, not an animation frame)"
    elif role == "unknown":
        label += " (animation status unknown; probe did not establish a still image)"
    else:
        label += f" (animation frame {scope['animation_frame_index']})"
    fields = ["only this decoded frame was analyzed"]
    count = scope["decoder_frame_count"]
    strict_apng = scope["format"] == "APNG" and scope["decoder_frame_index"] > 0
    if count is not None:
        count_label = "validated frame-control count" if strict_apng else "decoder-reported count"
        fields.append(f"{count_label} {count}" + (" including fallback image" if scope["has_default_image"] else ""))
    else:
        fields.append("total frame count unknown")
    if scope["duration_ms"] is not None:
        fields.append(f"{'frame-control' if strict_apng else 'decoder'} delay {scope['duration_ms']} ms")
    if scope["loop_field"] is not None:
        fields.append(f"raw loop field {scope['loop_field']} ({scope['loop_field_kind']})")
    if scope["format"] == "APNG":
        fields.append("later APNG indices use strict 8-bit selection; partial-alpha overlaps may be refused"
                      if scope["decoder_frame_index"] == 0 else
                      "strict APNG composition; partial-alpha overlaps refused")
    return f"source frame: {label}; " + "; ".join(fields)
