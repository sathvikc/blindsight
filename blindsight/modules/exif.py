"""EXIF metadata: capture date, device, GPS presence, orientation.

GPS coordinates are reduced to a presence flag rather than exact location — the
descriptor is meant to inform an LLM, not to leak precise positions by default.
"""

from __future__ import annotations

from typing import Any

from PIL.ExifTags import TAGS

from ..context import ImageContext

NAME = "exif"
TITLE = "EXIF"


def run(ctx: ImageContext) -> dict[str, Any]:
    exif = ctx.pil.getexif()
    view = ctx.source_orientation
    absent_display_tag = view is not None and view.get("requested_frame") == "display" and view["code"] is None
    if not exif and (view is None or absent_display_tag):
        return {"present": False}

    tags = {TAGS.get(k, k): v for k, v in exif.items()}

    make = str(tags.get("Make", "")).strip()
    model = str(tags.get("Model", "")).strip()
    device = " ".join(p for p in (make, model) if p) or None

    date = tags.get("DateTime") or tags.get("DateTimeOriginal")
    date = str(date).split(" ")[0].replace(":", "-") if date else None

    orientation = None
    if view is not None and view["valid"]:
        w, h = view["display_size"]
        orientation = "landscape" if w > h else "portrait" if h > w else "square"

    gps = exif.get_ifd(0x8825) if hasattr(exif, "get_ifd") else None
    has_gps = bool(gps)

    present = any((device, date, orientation, has_gps))
    return {
        "present": present,
        "date": date,
        "device": device,
        "gps": "available" if has_gps else None,
        "orientation": orientation,
    }


def render(data: dict[str, Any]) -> list[str]:
    if not data.get("present"):
        return ["none"]
    lines = []
    for key in ("date", "device", "gps", "orientation"):
        if data.get(key):
            label = "display orientation" if key == "orientation" else key
            lines.append(f"{label}: {data[key]}")
    return lines or ["none"]
