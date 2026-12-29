"""Shared local extraction and original-pixel region handling.

Only the MCP adapter resolves remote or inline sources. The Python and CLI
entry points supply a local path, never network data.
"""
from __future__ import annotations

import os
import tempfile
from contextlib import ExitStack

from .animation import check_frame_request
from .color_management import check_color_request, prepare_icc_source, convert_icc_srgb
from .context import (DEFAULT_OCR_WORD_LIMIT, has_alpha_data, load_measured_image,
                      load_tiff_page, visual_rgba, orient_visual, gray16_visual_rgb)
from .extractor import SelectionError


class SourceError(Exception):
    """The requested image or region could not be processed."""


def _mask_generated_paths(message: str, paths: list[str]) -> str:
    for path in paths:
        message = message.replace(repr(path), repr("<temporary image>"))
        message = message.replace(repr(path)[1:-1], "<temporary image>")
        message = message.replace(path, "<temporary image>")
    return message


def _generated_path_error(exc: Exception, paths: list[str]) -> SourceError | None:
    """Keep the error detail but hide exact server-created image filenames.

    This is not general error-message redaction: caller-supplied paths, URLs and
    arbitrary messages retain their existing behavior. Decoder errors may quote
    a filename with repr, including escapes for unusual directory names.
    """
    # A built-in single-string KeyError adds repr around its argument. If that
    # argument already quotes a filename, str(exc) escapes it a second time.
    # Substitute in the argument first, then use Python's normal rendering.
    if type(exc) is KeyError and len(exc.args) == 1 and isinstance(exc.args[0], str):
        argument = exc.args[0]
        clean = _mask_generated_paths(argument, paths)
        if clean != argument:
            return SourceError(f"missing required argument {KeyError(clean)}")
    message = str(exc)
    clean = _mask_generated_paths(message, paths)
    if clean == message:
        return None
    if isinstance(exc, (SourceError, SelectionError)):
        return SourceError(clean)
    if isinstance(exc, KeyError):
        return SourceError(f"missing required argument {clean}")
    return SourceError(f"could not process image: {clean}")


def crop_coordinate(key, value):
    """Validate one normalized edge before any image I/O."""
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise SelectionError(f"{key} must be a number between 0 and 1")
    return float(value)


def validate_crop(crop):
    if type(crop) not in (tuple, list) or len(crop) != 4:
        raise SelectionError("crop must contain four normalized edges: x0, y0, x1, y1")
    coords = tuple(crop_coordinate(key, value) for key, value in zip(("x0", "y0", "x1", "y1"), crop))
    x0, y0, x1, y1 = coords
    if x1 <= x0 or y1 <= y0:
        raise SelectionError("region is empty: need x0 < x1 and y0 < y1")
    return coords


def resolve_crop_box(crop, w: int, h: int, *, min_side: int) -> tuple[int, int, int, int]:
    """Round validated normalized edges and require a nonempty pixel region."""
    x0, y0, x1, y1 = crop
    box = (round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h))
    if box[2] - box[0] < min_side or box[3] - box[1] < min_side:
        raise SourceError(
            f"region {crop} is smaller than {min_side}x{min_side} pixels of this "
            f"{w}x{h} image — widen it")
    return box


def _remove_if_exists(path):
    if os.path.exists(path):
        os.unlink(path)


def extract_resolved(path, label, selected, codes_backend, runner, *, data=None,
                     crop=None, ocr_word_limit=DEFAULT_OCR_WORD_LIMIT,
                     ocr_word_extents=False, frame_index=0, coordinate_frame="native",
                     ocr_order="spatial", color_mode="decoded", page_index=None):
    """Extract a validated selection from a resolved path or explicit bytes."""
    tmp_path: str | None = None
    generated_paths: list[str] = []
    region_info = None
    source_orientation = None
    source_frame = None
    source_page = None
    color_view = None
    try:
        with ExitStack() as cleanup:
            local_path = path
            if data is not None:
                fd, tmp_path = tempfile.mkstemp(prefix="blindsight-", suffix=".img")
                generated_paths.append(tmp_path)
                cleanup.callback(_remove_if_exists, tmp_path)
                with os.fdopen(fd, "wb") as fh:
                    fh.write(data)
                local_path = tmp_path

            if crop is not None:
                from PIL import Image

                x0, y0, x1, y1 = crop
                check_frame_request(local_path, frame_index)
                check_color_request(local_path, color_mode, frame_index)
                with ExitStack() as images:
                    if page_index is not None:
                        img, gray_key, source_orientation, source_page = load_tiff_page(local_path, page_index)
                        images.callback(img.close)
                        profile = None
                    else:
                        original = images.enter_context(Image.open(local_path))
                        profile = prepare_icc_source(original) if color_mode == "icc-srgb" else None
                        img, gray_key, source_orientation, source_frame = load_measured_image(
                            original, frame_index, coordinate_frame=coordinate_frame)
                        if img is not original:
                            images.callback(img.close)
                    display = coordinate_frame == "display"
                    if profile is not None or display:
                        # Preserve alpha until after ICC conversion, orientation
                        # and crop, so the same local pixels are composited as in
                        # the full descriptor. The temporary raster is already RGB.
                        if profile is not None:
                            rgba = visual_rgba(img, gray_key) if has_alpha_data(img) else None
                            raster = convert_icc_srgb(img, profile, rgba)
                            color_view = profile.view()
                            del rgba
                        else:
                            raster = gray16_visual_rgb(img) if source_frame is None and source_page is None else None
                            if raster is None:
                                raster = visual_rgba(img, gray_key) if has_alpha_data(img) else img.convert("RGB")
                        if display:
                            raster = orient_visual(raster, source_orientation)
                        w, h = raster.size
                        if display and [w, h] != source_orientation["analyzed_size"]:
                            raise ValueError("display transform dimensions do not match source orientation")
                    else:
                        w, h = img.size
                    box = resolve_crop_box(crop, w, h, min_side=4)
                    if profile is not None or display:
                        region = raster.crop(box)
                        del raster
                        if region.mode == "RGBA" and region.getchannel("A").getextrema() == (255, 255):
                            region = region.convert("RGB")
                    elif has_alpha_data(img):
                        # Convert while the source transparency key is still present.
                        region = visual_rgba(img.crop(box), gray_key)
                        if region.getchannel("A").getextrema() == (255, 255):
                            region = region.convert("RGB")
                    else:
                        region = gray16_visual_rgb(img, box) if source_frame is None and source_page is None else None
                        if region is None:
                            region = img.convert("RGB").crop(box)
                    # Do not mistake copied source metadata for crop metadata.
                    region.info.clear()
                    applied = source_orientation is not None and source_orientation["exif_applied"]
                    region_info = {"original_width": w, "original_height": h,
                                   "box_pixels": list(box),
                                   "coordinate_frame": "crop-local-display" if applied or display else "crop-local-encoded",
                                   "exif_applied": applied}
                    if page_index is not None:
                        region_info.update(coordinate_frame="crop-local-tiff-page", page_index=page_index)
                    if display:
                        region_info["requested_frame"] = "display"
                fd, crop_path = tempfile.mkstemp(prefix="blindsight-crop-",
                                                 suffix=".png")
                generated_paths.append(crop_path)
                cleanup.callback(_remove_if_exists, crop_path)
                os.close(fd)
                region.save(crop_path)
                if tmp_path is not None:
                    os.unlink(tmp_path)
                local_path = crop_path
                label = (f"{label} [region x={x0:.2f}-{x1:.2f}, "
                         f"y={y0:.2f}-{y1:.2f}]")

            descriptor = runner(local_path, selected, codes_backend, ocr_word_limit=ocr_word_limit,
                                          ocr_word_extents=ocr_word_extents,
                                          frame_index=0 if region_info is not None else frame_index,
                                          coordinate_frame="native" if region_info is not None else coordinate_frame,
                                          ocr_order=ocr_order,
                                          color_mode="decoded" if region_info is not None else color_mode,
                                          page_index=None if region_info is not None else page_index)
            descriptor.source = label
            descriptor.region = region_info
            if region_info is not None:
                descriptor.source_orientation = source_orientation
                descriptor.source_frame = source_frame
                descriptor.source_page = source_page
                descriptor.color_view = color_view
            return descriptor
    except Exception as exc:
        clean = _generated_path_error(exc, generated_paths)
        if clean is not None:
            raise clean from None
        raise
