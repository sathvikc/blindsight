"""Shared image context passed to every module.

Loading and colour-space conversions happen once, here, instead of inside each
module. Modules read whichever representation they need (PIL, RGB, grayscale,
or OpenCV's BGR) without re-decoding the file.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image


DEFAULT_OCR_WORD_LIMIT = 80
MAX_OCR_WORD_LIMIT = 2000


class ModuleUnavailable(Exception):
    """Raised by a module when an optional dependency or resource is missing.

    The orchestrator turns this into a graceful "unavailable" result rather than
    letting it abort the whole extraction.
    """


@dataclass
class ImageContext:
    """Pre-decoded views of a single image."""

    path: str
    pil: Image.Image          # Original decoded PIL image, including metadata
    rgb: np.ndarray           # H x W x 3, uint8, RGB
    gray: np.ndarray          # H x W, uint8
    width: int
    height: int
    codes_backend: str = "opencv"
    # Private component masks for the derived layout pass only (not serialized).
    layout_region_masks: list[np.ndarray | None] | None = None

    ocr_word_limit: int = DEFAULT_OCR_WORD_LIMIT
    ocr_word_extents: bool = False

    _visual_pil: Image.Image | None = None
    image_view: dict | None = None

    @property
    def visual_pil(self) -> Image.Image:
        """Full-resolution visual view used consistently by built-in modules."""
        return self.pil if self._visual_pil is None else self._visual_pil

    @property
    def bgr(self) -> np.ndarray:
        """OpenCV-ordered (BGR) view of the image."""
        return self.rgb[:, :, ::-1]


def check_image_size(image: Image.Image) -> None:
    """Refuse Pillow's decompression-bomb warning range before loading pixels.

    The working-side limit only applies *after* decoding the full original.
    """
    if Image.MAX_IMAGE_PIXELS is not None and image.width * image.height > Image.MAX_IMAGE_PIXELS:
        raise ValueError(f"image exceeds {Image.MAX_IMAGE_PIXELS} pixels")


def has_alpha_data(image: Image.Image) -> bool:
    """Whether the decoded frame carries alpha or a transparency key."""
    return any(band in ("A", "a") for band in image.getbands()) or "transparency" in image.info


def decoded_png_gray_key(image: Image.Image) -> int | None:
    """Validate PNG transparency before a decoder loses sample precision.

    Pillow expands 1/2/4-bit grayscale samples to eight bits, but versions
    differ in how they report a 1-bit white key and may leave keys at source
    precision. Its 16-bit keyed conversions can
    lose information irreversibly. Reject those before any visual extraction.
    The opened source is seekable; restore the decoder's file position.
    """
    if image.format != "PNG" or "transparency" not in image.info:
        return None
    fp = getattr(image, "fp", None)
    if fp is None:
        raise ValueError("PNG transparency encoding unavailable before decoding")
    position = fp.tell()
    try:
        fp.seek(0)
        header = fp.read(29)
    finally:
        fp.seek(position)
    if (len(header) != 29 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"):
        raise ValueError("invalid PNG header for transparency decoding")
    depth, color_type = header[24:26]
    if color_type in (0, 2) and depth == 16:
        raise ValueError("16-bit PNG transparency keys are unsupported; composite using a decoder that preserves the original key first")
    if color_type == 0 and depth in (1, 2, 4):
        key = image.info["transparency"]
        maximum = (1 << depth) - 1
        # Newer Pillow expands a 1-bit white key to 255 itself; older
        # supported builds return the encoded sample 1. Normalize both.
        if depth == 1 and key == 255:
            key = 1
        if type(key) is not int or not 0 <= key <= maximum:
            raise ValueError("invalid grayscale PNG transparency key")
        return key * (255 // maximum)
    return None


def load_visual_source(image: Image.Image) -> int | None:
    """Load a visual source only after validating any encoded PNG key."""
    check_image_size(image)
    png = image.format == "PNG"
    had_key = png and "transparency" in image.info
    gray_key = decoded_png_gray_key(image)
    image.load()
    if png and not had_key and "transparency" in image.info:
        # PNG tRNS must precede IDAT. Do not silently interpret late keys
        # after decoding has already discarded source precision.
        raise ValueError("PNG transparency key encountered after image data")
    return gray_key


def visual_rgba(image: Image.Image, gray_key: int | None = None) -> Image.Image:
    """Decode alpha without comparing expanded grayscale to a raw PNG key."""
    if gray_key is not None:
        rgba = image.convert("RGB").convert("RGBA")
        rgba.putalpha(image.point(lambda value: 0 if value == gray_key else 255))
        return rgba
    if image.mode == "La":
        # Pillow's direct La -> RGBA and La -> RGB conversions are unsupported.
        # Unassociate the grayscale samples first, then expand to RGBA.
        return image.convert("LA").convert("RGBA")
    return image if image.mode == "RGBA" else image.convert("RGBA")


def load_context(path: str, max_side: int = 1600, *, composite_alpha: bool = False) -> ImageContext:
    """Load an image into an :class:`ImageContext`.

    Large images are downscaled so per-pixel operations stay fast; the reported
    width/height remain the original dimensions so callers see the true size.
    EXIF orientation is *not* auto-applied here — the EXIF module reports it
    explicitly instead.
    """
    pil_original = Image.open(path)
    try:
        if composite_alpha:
            gray_key = load_visual_source(pil_original)
        else:
            check_image_size(pil_original)
            pil_original.load()
            gray_key = None
    except Exception:
        pil_original.close()
        raise
    orig_w, orig_h = pil_original.size

    visual = None
    view = None
    if composite_alpha and has_alpha_data(pil_original):
        rgba = visual_rgba(pil_original, gray_key)
        alpha = rgba.getchannel("A")
        histogram = alpha.histogram()
        zero, partial = histogram[0], sum(histogram[1:255])
        if zero or partial:
            visual = Image.new("RGB", pil_original.size, "white")
            visual.paste(rgba, mask=alpha)
            view = {
                "alpha_composite": "#ffffff",
                "alpha_zero_pixels": zero,
                "alpha_partial_pixels": partial,
                "alpha_opaque_pixels": histogram[255],
            }
        elif pil_original.mode in ("La", "RGBa"):
            # Associated alpha modes need the supported unassociated RGB view
            # even when every decoded alpha sample is opaque.
            visual = rgba.convert("RGB")
        del rgba, alpha
    rgb_pil = visual if visual is not None else pil_original.convert("RGB")
    longest = max(rgb_pil.size)
    if longest > max_side:
        scale = max_side / longest
        new_size = tuple(max(1, round(side * scale)) for side in rgb_pil.size)
        rgb_pil = rgb_pil.resize(new_size, Image.LANCZOS)

    rgb = np.asarray(rgb_pil, dtype=np.uint8)
    # Rec. 601 luma — matches what most CV tooling expects for grayscale.
    gray = np.dot(rgb[..., :3], [0.299, 0.587, 0.114]).astype(np.uint8)

    return ImageContext(
        path=path,
        pil=pil_original,
        rgb=rgb,
        gray=gray,
        width=orig_w,
        height=orig_h,
        _visual_pil=visual,
        image_view=view,
    )
