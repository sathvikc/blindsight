"""Render an :class:`ImageDescriptor` to text or JSON.

The text format is a single block with one ``[Section]`` per module — compact,
deterministic, and easy for a language model to parse. The JSON format mirrors
the same structure for programmatic use.
"""

from __future__ import annotations

from typing import Any

from .descriptor import ImageDescriptor
from .animation import frame_notice

_HEADER = "=== IMAGE DESCRIPTOR ==="
_FOOTER = "========================="


def validate_budget(max_chars: int | None) -> None:
    if max_chars is not None and (type(max_chars) is not int or max_chars < 1):
        raise ValueError("max_chars must be a positive integer")


def alpha_notice(view: dict[str, Any]) -> str:
    return (
        f"image view: transparency composited on white ({view['alpha_composite']}); "
        f"{view['alpha_zero_pixels']} fully transparent and "
        f"{view['alpha_partial_pixels']} partially transparent pixels. Other backgrounds may differ."
    )


def orientation_notice(view: dict[str, Any]) -> str:
    """One source-frame notice, including when EXIF/Stats are omitted."""
    if view.get("requested_frame") == "display":
        ew, eh = view["encoded_size"]
        w, h = view["analyzed_size"]
        reason = ("decoder reported no EXIF orientation" if view["code"] is None
                  else f"EXIF {view['code']} ({view['transform']})")
        applied = {"tiff-decoder": "applied by TIFF decoder",
                   "blindsight": "applied by Blindsight",
                   "none": "identity; no transform"}[view["applied_by"]]
        return f"source orientation: {reason}; encoded {ew}x{eh}; analyzed {w}x{h}, display pixels ({applied})"
    ew, eh = view["encoded_size"]
    dw, dh = view["decoded_size"]
    if view["valid"]:
        sw, sh = view["display_size"]
        display = f"EXIF {view['code']} ({view['transform']}); display {sw}x{sh}"
    else:
        display = "invalid EXIF orientation; display orientation unknown"
    frame = ("display pixels (orientation applied by TIFF decoder)"
             if view["exif_applied"] else "encoded pixels (no EXIF rotation)")
    return f"source orientation: {display}; encoded {ew}x{eh}; analyzed {dw}x{dh}, {frame}"


def color_notice(view: dict) -> str:
    return (f"colors: embedded {view['source_color_space']} ICC v{view['profile_version_major']} "
            "converted to 8-bit sRGB (relative colorimetric; no monitor profile)")


def page_notice(scope: dict) -> str:
    return (f"source page: TIFF main-directory index {scope['ifd_index']} (zero-based); "
            "only this page analyzed; total page count not measured")


def to_text(descriptor: ImageDescriptor, *, max_chars: int | None = None) -> str:
    """Return whole sections only. A budget affects presentation, not extraction."""
    validate_budget(max_chars)
    available = sum(1 for r in descriptor.results if r.available)
    lines = [
        _HEADER,
        f"source: {descriptor.source}",
        f"size: {descriptor.width}x{descriptor.height}",
        f"modules: {available}/{len(descriptor.results)} available",
    ]
    if descriptor.source_frame is not None:
        lines.append(frame_notice(descriptor.source_frame))
    if descriptor.source_page is not None:
        lines.append(page_notice(descriptor.source_page))
    if descriptor.source_orientation is not None:
        lines.append(orientation_notice(descriptor.source_orientation))
    if descriptor.color_view is not None:
        lines.append(color_notice(descriptor.color_view))
    if descriptor.image_view is not None:
        lines.append(alpha_notice(descriptor.image_view))
    if descriptor.region is not None:
        region = descriptor.region
        lines += [
            ("coordinates: crop-local fractions of selected TIFF decoder page"
             if region.get("page_index") is not None else
             "coordinates: crop-local fractions of display pixels"
             if region.get("requested_frame") == "display" else
             "coordinates: crop-local fractions of display pixels (orientation applied by TIFF decoder)"
             if region["exif_applied"] else "coordinates: crop-local fractions of encoded (not EXIF-rotated) pixels"),
            f"original_size: {region['original_width']}x{region['original_height']}",
            f"crop_pixels: {region['box_pixels']} (left,top,right,bottom; exclusive right/bottom)",
            "EXIF in crop is not source EXIF; inspect original for metadata.",
        ]
    lines.append("")
    sections = [(r, r.to_lines()) for r in descriptor.results]
    if max_chars is None:
        for _, section in sections:
            lines.extend(section)
            lines.append("")
        return "\n".join([*lines, _FOOTER])

    included = set()

    def assemble(chosen):
        omitted = [f"{r.name} ({'available' if r.available else 'unavailable'})"
                   for i, (r, _) in enumerate(sections) if i not in chosen]
        output = [*lines]
        if omitted:
            output.extend(["omitted complete sections (budget): " + ", ".join(omitted),
                           "Omitted evidence is unknown here; request the module or full output.", ""])
        for i, (_, section) in enumerate(sections):
            if i in chosen:
                output.extend([*section, ""])
        return "\n".join([*output, _FOOTER])

    full = assemble(set(range(len(sections))))
    if len(full) <= max_chars:
        return full
    # Prefer code/document evidence, but never cut a section or silently
    # imply it was empty. Preserve normal output order.
    priority = {"codes": 0, "ocr": 1, "tables": 2}
    order = sorted(range(len(sections)), key=lambda i: priority.get(sections[i][0].name, 3))
    # An omission entry itself uses characters. Including a short section
    # can therefore make a proper subset *smaller*. For every proper subset
    # the length changes independently by its section length minus the
    # omitted name/status and separator. Including all remaining
    # length-saving sections is the shortest possible completion of a trial.
    # The full set (without an omission notice) was checked above.
    empty_length = len(assemble(set()))
    saving = {i for i in order if len(assemble({i})) < empty_length}
    for i in order:
        saving.discard(i)
        trial = included | {i}
        if len(assemble(trial | saving)) <= max_chars:
            included = trial
    result = assemble(included)
    if len(result) > max_chars:
        raise ValueError("max_chars too small for descriptor and omission notice")
    return result


def to_json(descriptor: ImageDescriptor) -> dict[str, Any]:
    return {
        "source": descriptor.source,
        "width": descriptor.width,
        "height": descriptor.height,
        **({"source_frame": descriptor.source_frame} if descriptor.source_frame is not None else {}),
        **({"source_page": descriptor.source_page} if descriptor.source_page is not None else {}),
        **({"source_orientation": descriptor.source_orientation} if descriptor.source_orientation is not None else {}),
        **({"image_view": descriptor.image_view} if descriptor.image_view is not None else {}),
        **({"color_view": descriptor.color_view} if descriptor.color_view is not None else {}),
        **({"region": descriptor.region} if descriptor.region is not None else {}),
        "modules": {
            result.name: {
                "title": result.title,
                "available": result.available,
                "note": result.note,
                "data": result.data,
            }
            for result in descriptor.results
        },
    }
