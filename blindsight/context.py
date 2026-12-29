"""Shared image context passed to every module.

Loading and colour-space conversions happen once, here, instead of inside each
module. Mixed selections and plugins receive all working views (PIL, RGB,
grayscale and OpenCV's BGR). OCR alone uses the full visual PIL view.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import struct
import warnings
import zlib

import numpy as np
from PIL import Image

from .animation import (MAX_SELECTED_SOURCE_BYTES, check_frame_request,
                        finish_frame, prepare_frame)
from .tiff_pages import open_tiff_page, validate_page_index
from .color_management import (check_color_request, prepare_icc_source,
                               convert_icc_srgb, validate_color_mode)


DEFAULT_OCR_WORD_LIMIT = 80
MAX_OCR_WORD_LIMIT = 2000
_MAX_PNG_METADATA_CHUNKS = 16_384
_GRAY_BATCH_PIXELS = 256 * 1024


class ModuleUnavailable(Exception):
    """Raised by a module when an optional dependency or resource is missing.

    The orchestrator turns this into a graceful "unavailable" result rather than
    letting it abort the whole extraction.
    """


class DisplayCoordinateError(ValueError):
    """Explicit display orientation could not be verified.

    ``reason`` is a stable diagnostic code. ``native_retry`` indicates that
    an explicit native-pixel request is a possible alternative, not a promise
    that decoding will succeed. No coordinate frame is changed automatically.
    """

    def __init__(self, reason: str, detail: str, *, native_retry: bool = False):
        self.reason = reason
        self.native_retry = native_retry
        message = f"{detail} [display_coordinates:{reason}]"
        if native_retry:
            message += ('. To try decoder-native pixels, use coordinate_frame="native" '
                        '(CLI: --coordinate-frame native). Recompute any crop in native coordinates. '
                        'Decoding may still fail.')
        super().__init__(message)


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
    source_orientation: dict | None = None
    source_frame: dict | None = None
    ocr_order: str = "spatial"
    # The geometry-link pass preserves its original spatial-line priority.
    ocr_spatial_line_boxes: list[dict] | None = None
    color_view: dict | None = None
    source_page: dict | None = None

    @property
    def visual_pil(self) -> Image.Image:
        """Full-resolution visual view used consistently by built-in modules."""
        return self.pil if self._visual_pil is None else self._visual_pil

    @property
    def bgr(self) -> np.ndarray:
        """OpenCV-ordered (BGR) view of the image."""
        return self.rgb[:, :, ::-1]


@dataclass
class _OCRContext:
    """Internal full-resolution view for the built-in OCR module alone.

    It deliberately has no working RGB/gray arrays. Plugins and every mixed
    selection continue to receive the complete ImageContext.
    """

    path: str
    pil: Image.Image
    width: int
    height: int
    codes_backend: str = "opencv"
    layout_region_masks: None = None
    ocr_word_limit: int = DEFAULT_OCR_WORD_LIMIT
    ocr_word_extents: bool = False
    _visual_pil: Image.Image | None = None
    image_view: dict | None = None
    source_orientation: dict | None = None
    source_frame: dict | None = None
    ocr_order: str = "spatial"
    ocr_spatial_line_boxes: list[dict] | None = None
    color_view: dict | None = None
    source_page: dict | None = None

    ocr_language: str | None = None

    @property
    def visual_pil(self) -> Image.Image:
        return self.pil if self._visual_pil is None else self._visual_pil


def check_image_size(image: Image.Image) -> None:
    """Refuse Pillow's decompression-bomb warning range before loading pixels.

    The working-side limit only applies *after* decoding the full original.
    """
    if Image.MAX_IMAGE_PIXELS is not None and image.width * image.height > Image.MAX_IMAGE_PIXELS:
        raise ValueError(f"image exceeds {Image.MAX_IMAGE_PIXELS} pixels")


def has_alpha_data(image: Image.Image) -> bool:
    """Whether the decoded frame carries alpha or a transparency key."""
    return any(band in ("A", "a") for band in image.getbands()) or "transparency" in image.info


def _png_chunk_headers(fp, metadata: str):
    """Walk bounded chunk headers; callers may inspect bytes at the current offset."""
    fp.seek(0, 2)
    end = fp.tell()
    fp.seek(33)
    for _ in range(_MAX_PNG_METADATA_CHUNKS):
        header = fp.read(8)
        if len(header) != 8:
            raise ValueError(f"truncated PNG {metadata} metadata")
        length, tag = struct.unpack(">I4s", header)
        next_offset = fp.tell() + length + 4
        if next_offset > end:
            raise ValueError(f"truncated PNG {metadata} metadata")
        yield length, tag
        fp.seek(next_offset)
        if tag == b"IEND":
            return
    raise ValueError(f"PNG {metadata} metadata chunk cap exceeded")


def _raw_png_key(fp, depth: int, color_type: int) -> bytes:
    """Validate one pre-IDAT transparency chunk without reading raster bytes."""
    key = None
    palette_entries = None
    seen_data = False
    label = {0: "grayscale", 2: "RGB", 3: "palette"}.get(color_type, "unsupported")
    for length, tag in _png_chunk_headers(fp, "transparency"):
        if tag == b"IDAT":
            if key is None:
                raise ValueError("PNG transparency key unavailable before image data")
            seen_data = True
        if tag == b"PLTE" and color_type in (2, 3):
            if key is not None:
                raise ValueError("PNG palette follows transparency key")
            if color_type == 3:
                if palette_entries is not None or length % 3 or not 0 < length <= 3 * min(256, 1 << depth):
                    raise ValueError("invalid PNG palette for transparency")
                palette_entries = length // 3
        if tag == b"tRNS":
            if color_type == 3:
                valid_length = palette_entries is not None and length <= palette_entries
            else:
                valid_length = length == {0: 2, 2: 6}.get(color_type)
            if seen_data or key is not None or not valid_length:
                raise ValueError(f"invalid, late or duplicate {label} PNG transparency chunk")
            raw, crc = fp.read(length), fp.read(4)
            if len(raw) != length or len(crc) != 4 or zlib.crc32(tag + raw) != int.from_bytes(crc, "big"):
                raise ValueError(f"invalid {label} PNG transparency checksum")
            key = raw
    if not seen_data:
        raise ValueError("PNG transparency key unavailable before image data")
    return key


def _png_display_exif_chunk(image: Image.Image) -> tuple[int, bytes] | None:
    """Record one eXIf chunk's length and CRC without reading its payload.

    Historical PNG extensions allowed one eXIf after IDAT, but never between
    IDAT chunks. Keep that compatibility for explicit display coordinates.
    """
    fp = getattr(image, "fp", None)
    if fp is None:
        raise ValueError("PNG EXIF source metadata unavailable")
    position = fp.tell()
    exif = None
    seen_data = exif_after_data = False
    try:
        for length, tag in _png_chunk_headers(fp, "EXIF"):
            if tag == b"IDAT":
                if exif_after_data:
                    raise DisplayCoordinateError("png_exif_misplaced", "PNG eXIf chunk between image data chunks", native_retry=True)
                seen_data = True
            elif tag == b"eXIf":
                if exif is not None:
                    raise DisplayCoordinateError("png_exif_duplicate", "duplicate PNG eXIf chunk", native_retry=True)
                fp.seek(length, 1)
                exif = length, fp.read(4)
                exif_after_data = seen_data
        return exif
    finally:
        fp.seek(position)


def _verify_png_display_exif(image: Image.Image, source: tuple[int, bytes]) -> None:
    """Compare the decoder-retained eXIf bytes to their actual chunk checksum."""
    raw = image.info.get("exif")
    # Pillow adds this JPEG-style prefix; the PNG payload contains only TIFF.
    if not isinstance(raw, bytes) or not raw.startswith(b"Exif\0\0"):
        raise DisplayCoordinateError("png_exif_decoder_mismatch", "decoder EXIF does not match source PNG eXIf", native_retry=True)
    payload = memoryview(raw)[6:]
    length, checksum = source
    crc = zlib.crc32(payload, zlib.crc32(b"eXIf"))
    if len(payload) != length or struct.pack(">I", crc) != checksum:
        raise DisplayCoordinateError("png_exif_decoder_mismatch", "decoder EXIF does not match source PNG eXIf length or checksum", native_retry=True)


def png_sample_fields(image: Image.Image, *, purpose: str) -> tuple[int, int]:
    """Read the original IHDR depth and color type before Pillow expands samples."""
    fp = getattr(image, "fp", None)
    if fp is None:
        raise ValueError(f"PNG {purpose} encoding unavailable before decoding")
    position = fp.tell()
    try:
        fp.seek(0)
        header = fp.read(29)
    finally:
        fp.seek(position)
    if (len(header) != 29 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"):
        raise ValueError(f"invalid PNG header for {purpose} decoding")
    return tuple(header[24:26])


def decoded_png_gray_key(image: Image.Image) -> int | None:
    """Validate supported PNG transparency and return an expanded gray key.

    Pillow expands 1/2/4-bit grayscale samples to eight bits. Read the raw
    key because decoded metadata can lose its original value. PNG requires
    masking unused high bits. For the other supported keyed formats, only
    validate the chunk; keep the existing decoder conversion. Reject 16-bit
    keys because the decoded raster may have lost sample precision.
    The opened source is seekable; restore the decoder's file position.
    """
    if image.format != "PNG" or "transparency" not in image.info:
        return None
    depth, color_type = png_sample_fields(image, purpose="transparency")
    fp = image.fp
    position = fp.tell()
    if color_type in (0, 2) and depth == 16:
        raise ValueError("16-bit PNG transparency keys are unsupported; composite using a decoder that preserves the original key first")
    try:
        raw = _raw_png_key(fp, depth, color_type)
    finally:
        fp.seek(position)
    if color_type == 0 and depth in (1, 2, 4):
        maximum = (1 << depth) - 1
        key = int.from_bytes(raw, "big") & maximum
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


def gray16_png_rgb(image: Image.Image, box: tuple[int, int, int, int] | None = None) -> Image.Image | None:
    """Reduce a decoded opaque still grayscale PNG's unsigned samples to RGB8.

    Pillow's generic I/I;16 to RGB conversion clips values above 255. The
    PNG decoder has retained all samples in this mode, so use a full-range
    nearest-code lookup instead. This does not apply a transfer function,
    normalize observed min/max, or recover lost high-depth color/alpha.
    Call only after the existing key/size/load checks, for a still image.
    """
    if (image.format != "PNG" or image.mode not in ("I", "I;16", "I;16L", "I;16B", "I;16N")
            or has_alpha_data(image)):
        return None
    return _gray16_rgb(image, box)


def gray16_visual_rgb(image: Image.Image, box: tuple[int, int, int, int] | None = None) -> Image.Image | None:
    """Native opaque unsigned grayscale PNG16 or verified MINISBLACK TIFF16.

    A TIFF decoder may already have applied orientation. Use its retained
    samples in that same coordinate frame; neither infer scientific intensity
    nor invert white-is-zero, expand signed data or interpret an ICC profile.
    Other TIFF layouts keep their previous behavior. Do not enumerate pages.
    """
    if image.format != "TIFF":
        return gray16_png_rgb(image, box)
    if (image.mode not in ("I;16", "I;16L", "I;16B", "I;16N")
            or has_alpha_data(image) or getattr(image, "is_animated", None) is not False
            or image.tell() != 0):
        return None
    tags = image.tag_v2
    if (tags.get(258) != (16,) or tags.get(262) != 1
            or tags.get(277, 1) != 1 or tags.get(339, (1,)) != (1,)
            or 338 in tags):
        return None
    return _gray16_rgb(image, box)


def gray16_samples(image: Image.Image, box: tuple[int, int, int, int] | None = None) -> np.ndarray:
    """Validate retained unsigned 16-bit samples after explicit source checks."""
    # A native crop can reduce just its decoded source rectangle because
    # sample mapping is pointwise. Display orientation still uses the full view.
    samples = np.asarray(image if box is None else image.crop(box))
    error = f"invalid decoded unsigned {image.format}16 grayscale samples"
    # Pillow historically exposed PNG16 through signed I (int32), whereas
    # current versions use unsigned I;16. Never wrap unexpected samples.
    if samples.ndim != 2 or samples.dtype.kind not in ("i", "u") or samples.dtype.itemsize < 2:
        raise ValueError(error)
    if (samples.dtype.kind, samples.dtype.itemsize) != ("u", 2):
        if samples.min() < 0 or samples.max() > 65535:
            raise ValueError(error)
    return samples


def _gray16_rgb(image: Image.Image, box: tuple[int, int, int, int] | None) -> Image.Image:
    samples = gray16_samples(image, box)
    # 65535 / 255 == 257; no half-integer ties, and uint32 avoids overflow.
    lookup = ((np.arange(65536, dtype=np.uint32) + 128) // 257).astype(np.uint8)
    return Image.fromarray(lookup[samples]).convert("RGB")


_EXIF_TRANSFORMS = {
    1: "identity", 2: "mirror-horizontal", 3: "rotate-180", 4: "mirror-vertical",
    5: "transpose", 6: "rotate-90-clockwise", 7: "transverse", 8: "rotate-90-counterclockwise",
}


def _read_ifd0_orientation(stream) -> int | None:
    """Check only the classic TIFF IFD0 Orientation entry, not other tag payloads.

    A decoder may discard malformed entries and report no tag. Read at most
    the 16-bit entry count (65,535 * 12 bytes), with bounds and cursor restore.
    BigTIFF and unreadable IFD0 are not verified by this narrow check.
    """
    position = stream.tell()
    try:
        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(0)
        header = stream.read(8)
        if len(header) != 8 or header[:2] not in (b"II", b"MM"):
            raise ValueError("unrecognized TIFF/EXIF header")
        endian = "<" if header[:2] == b"II" else ">"
        magic, offset = struct.unpack(endian + "HI", header[2:])
        if magic != 42:
            raise ValueError("display coordinates require classic TIFF/EXIF IFD0 (not BigTIFF)")
        if offset < 8 or offset + 2 > size:
            raise ValueError("IFD0 offset outside source metadata")
        stream.seek(offset)
        count_data = stream.read(2)
        if len(count_data) != 2:
            raise ValueError("truncated IFD0 entry count")
        count = struct.unpack(endian + "H", count_data)[0]
        length = count * 12
        # The table must include the next-IFD pointer, but never follow it.
        if offset + 2 + length + 4 > size:
            raise ValueError("IFD0 table outside source metadata")
        entries = stream.read(length)
        if len(entries) != length:
            raise ValueError("truncated IFD0 table")
        code = None
        found = False
        for pos in range(0, length, 12):
            tag, field_type, field_count = struct.unpack_from(endian + "HHI", entries, pos)
            if tag != 274:
                continue
            if found:
                raise ValueError("duplicate IFD0 Orientation entries")
            found = True
            if field_type != 3 or field_count != 1:
                raise ValueError("IFD0 Orientation must be one SHORT value")
            code = struct.unpack_from(endian + "H", entries, pos + 8)[0]
        return code
    finally:
        stream.seek(position)


def _orientation_tag(image: Image.Image, *, strict: bool = False):
    try:
        if strict:
            with warnings.catch_warnings(record=True) as recorded:
                warnings.simplefilter("always")
                # Some decoders cache EXIF while opening/loading pixels, so
                # a malformed APP1/eXIf warning may already have happened.
                # Reparse available raw metadata, not the image pixels, before
                # accepting the decoder's orientation or absent-tag report.
                raw_exif = image.info.get("exif") if image.format in ("JPEG", "PNG") else None
                if image.format == "TIFF":
                    fp = getattr(image, "fp", None)
                    if fp is None:
                        raise ValueError("original TIFF IFD0 unavailable")
                    raw_code = _read_ifd0_orientation(fp)
                elif raw_exif is not None:
                    if not isinstance(raw_exif, bytes):
                        raise ValueError("raw EXIF bytes unavailable")
                    tiff = raw_exif[6:] if raw_exif.startswith(b"Exif\0\0") else raw_exif
                    raw_code = _read_ifd0_orientation(BytesIO(tiff))
                    parsed = Image.Exif()
                    parsed.load(raw_exif)
                    parsed.get(274)
                else:
                    raw_code = None
                value = image.getexif().get(274)
            if recorded:
                raise ValueError("cannot verify source EXIF orientation")
            if raw_code != value:
                raise ValueError("IFD0 Orientation disagrees with decoder-reported orientation")
            return value
        return image.getexif().get(274)
    except Exception as exc:
        # Malformed optional metadata must not break unrelated visual modules.
        # The TIFF decoder's own handling of corrupt headers can still raise.
        if strict:
            raise DisplayCoordinateError("exif_orientation_unverified",
                                         f"cannot read source EXIF orientation: {exc}",
                                         native_retry=image.format in ("JPEG", "PNG")) from exc
        if image.format == "TIFF":
            return image.tag_v2.get(274)
        return None


def _valid_orientation(value) -> bool:
    return type(value) is int and value in _EXIF_TRANSFORMS


def reject_heif_source(image: Image.Image) -> None:
    """HEIF plugins may select and transform a primary without stored-frame evidence."""
    if image.format in ("HEIF", "HEIC"):
        raise ValueError(
            "direct HEIF/HEIC decoding is unsupported; supply an explicitly selected primary "
            "as a local decoded PNG proxy"
        )


def reject_unverified_encoded_source(image: Image.Image) -> None:
    """Pairwise operations promise encoded coordinates; refuse unverified frames."""
    reject_heif_source(image)
    if image.format == "TIFF":
        code = _orientation_tag(image)
        if _valid_orientation(code) and code != 1:
            raise ValueError("pairwise encoded coordinates do not support nonidentity TIFF orientation; supply an explicitly oriented raster")


def validate_coordinate_frame(value: str, frame_index: int = 0) -> None:
    if type(value) is not str or value not in ("native", "display"):
        raise ValueError("coordinate_frame must be native or display")
    if value == "display" and frame_index != 0:
        raise ValueError("display coordinates do not support later frame selection")


def display_orientation(image: Image.Image, view: dict | None) -> dict:
    """Select the display contract only after examining the original tag."""
    if view is None:
        # Verified absence of the raw and decoder-reported orientation is identity.
        size = list(image.size)
        return {"code": None, "valid": None, "transform": "identity",
                "encoded_size": size, "display_size": size, "decoded_size": size,
                "coordinate_frame": "display-image-normalized", "exif_applied": False,
                "requested_frame": "display", "applied_by": "none", "analyzed_size": size}
    if not view["valid"]:
        raise DisplayCoordinateError("invalid_exif_orientation",
                                     "invalid EXIF orientation; display coordinates unavailable",
                                     native_retry=image.format in ("JPEG", "PNG"))
    applied_by = ("tiff-decoder" if view["exif_applied"] else
                  "blindsight" if view["code"] != 1 else "none")
    return {**view, "coordinate_frame": "display-image-normalized",
            "exif_applied": applied_by != "none", "requested_frame": "display",
            "applied_by": applied_by, "analyzed_size": view["display_size"]}


def orient_visual(image: Image.Image, view: dict | None) -> Image.Image:
    """Apply the EXIF transform precisely once to a separately decoded visual view."""
    if view is None or view.get("applied_by") != "blindsight":
        return image
    op = {2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180,
          4: Image.Transpose.FLIP_TOP_BOTTOM, 5: Image.Transpose.TRANSPOSE,
          6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
          8: Image.Transpose.ROTATE_90}
    return image.transpose(op[view["code"]])


def load_measured_source(image: Image.Image, frame_index: int = 0, *,
                         coordinate_frame: str = "native") -> tuple[int | None, dict | None, dict | None]:
    """Preserve the source orientation before TIFF decoding consumes it.

    Pillow exposes the display size even before loading an oriented TIFF, so
    read the encoded width/height from its image IFD instead. Do not apply any
    transformation ourselves. For PNG/JPEG, obtain EXIF only after validated
    alpha loading (PNG EXIF access can itself trigger decoding).
    """
    validate_coordinate_frame(coordinate_frame, frame_index)
    display = coordinate_frame == "display"
    check_image_size(image)
    if display and (image.format not in ("JPEG", "PNG", "TIFF")
                    or getattr(image, "is_animated", False)):
        raise ValueError("display coordinates support still JPEG, PNG and single-page TIFF only")
    frame_scope = prepare_frame(image, frame_index)
    reject_heif_source(image)
    if display and frame_scope is not None:
        raise ValueError("display coordinates do not support animation")

    png_exif = _png_display_exif_chunk(image) if display and image.format == "PNG" else None
    tiff = image.format == "TIFF"
    if tiff:
        raw_code = _orientation_tag(image, strict=display)
        encoded_size = (image.tag_v2.get(256), image.tag_v2.get(257))
    else:
        raw_code = None
        encoded_size = image.size
    gray_key = load_visual_source(image)
    frame_scope = finish_frame(image, frame_scope)
    if png_exif is not None:
        _verify_png_display_exif(image, png_exif)
    if not tiff:
        raw_code = _orientation_tag(image, strict=display)
    if raw_code is None:
        if tiff and display and not all(type(n) is int and n > 0 for n in encoded_size):
            raise ValueError("cannot establish encoded orientation dimensions")
        if tiff and all(type(n) is int and n > 0 for n in encoded_size) and image.size != encoded_size:
            raise ValueError("cannot verify TIFF coordinate frame without source orientation")
        return gray_key, display_orientation(image, None) if display else None, frame_scope

    if any(type(n) is not int or n < 1 for n in encoded_size):
        raise ValueError("cannot establish encoded orientation dimensions")
    decoded_size = image.size
    valid = _valid_orientation(raw_code)
    code = raw_code if type(raw_code) is int else None
    display_size = (encoded_size[::-1] if code in (5, 6, 7, 8) else encoded_size) if valid else None
    applied = tiff and valid and code != 1
    if applied:
        # Supported Pillow decoders apply orientation and consume the tag.
        # If that observation changes, do not claim the transformed frame.
        if _orientation_tag(image) is not None or decoded_size != display_size:
            raise ValueError("cannot verify decoder-applied TIFF orientation coordinate frame")
    elif decoded_size != encoded_size:
        raise ValueError("cannot verify encoded orientation coordinate frame")
    view = {
        "code": code,
        "valid": valid,
        "transform": _EXIF_TRANSFORMS[code] if valid else None,
        "encoded_size": list(encoded_size),
        "display_size": list(display_size) if display_size is not None else None,
        "decoded_size": list(decoded_size),
        "coordinate_frame": "display-image-normalized" if applied else "encoded-image-normalized",
        "exif_applied": applied,
    }
    return gray_key, display_orientation(image, view) if display else view, frame_scope


def load_measured_image(image: Image.Image, frame_index: int = 0, *,
                        coordinate_frame: str = "native"):
    """Return the measured image plus source metadata.

    The legacy still/GIF/WebP path retains its original decoder image. A
    selected APNG uses an independently composited RGBA canvas instead of
    Pillow's APNG animation blending. The caller owns both open images.
    """
    validate_coordinate_frame(coordinate_frame, frame_index)
    if (frame_index and image.format == "PNG"
            and (getattr(image, "is_animated", False)
                 or getattr(image, "custom_mimetype", None) == "image/apng")):
        from .apng import decode_apng

        check_image_size(image)
        fp = getattr(image, "fp", None)
        if fp is None:
            raise ValueError("selected APNG source bytes unavailable")
        position = fp.tell()
        try:
            fp.seek(0)
            raw = fp.read(MAX_SELECTED_SOURCE_BYTES + 1)
        finally:
            fp.seek(position)
        selected, scope = decode_apng(raw, frame_index)
        # Keep original decoder-exposed source metadata, but never carry
        # stale frame-local transparency, rectangle, disposal or timing
        # fields into the reconstructed canvas. The raw eXIf chunk, when
        # present after IDAT, is supplied by the bounded parser.
        selected.format = "PNG"
        metadata = {k: v for k, v in image.info.items()
                    if k not in ("transparency", "duration", "loop", "default_image",
                                 "bbox", "disposal", "blend")}
        metadata.update(selected.info)
        metadata.update(duration=scope["duration_ms"], loop=scope["loop_field"])
        selected.info = metadata
        try:
            gray_key, orientation, _ = load_measured_source(selected)
        except Exception:
            selected.close()
            raise
        return selected, gray_key, orientation, scope
    return image, *load_measured_source(image, frame_index, coordinate_frame=coordinate_frame)


def load_tiff_page(path, page_index):
    """Open exactly one preflighted IFD, then reuse native TIFF decoding."""
    image, scope, encoded, code, mode = open_tiff_page(path, page_index)
    try:
        with warnings.catch_warnings(record=True) as recorded:
            warnings.simplefilter("always")
            gray_key, orientation, frame = load_measured_source(image)
            expected = encoded[::-1] if code in (5, 6, 7, 8) else encoded
            if (frame is not None or image.size != expected or image.mode != mode
                    or (orientation is None) != (code is None)
                    or (orientation is not None and orientation["code"] != code)):
                raise ValueError("selected TIFF page orientation disagrees with decoder")
        if recorded:
            raise ValueError("selected TIFF decoder reported a warning")
        return image, gray_key, orientation, scope
    except Exception:
        image.close()
        raise


def _luma8(rgb: np.ndarray) -> np.ndarray:
    """Rec. 601 luma with the existing float-dot truncation.

    Row blocks bound the temporary float64 channel conversion on the
    working raster. Keep the same dot/cast operation: fixed-point or a
    different summation order changes some integer-boundary RGB values.
    """
    height, width = rgb.shape[:2]
    rows = max(1, _GRAY_BATCH_PIXELS // width)
    weights = [0.299, 0.587, 0.114]
    if rows >= height:
        return np.dot(rgb[..., :3], weights).astype(np.uint8)
    gray = np.empty((height, width), dtype=np.uint8)
    for start in range(0, height, rows):
        gray[start:start + rows] = np.dot(rgb[start:start + rows, ..., :3], weights).astype(np.uint8)
    return gray


def _working_rgb_image(pil_original: Image.Image, visual: Image.Image | None, *,
                       composite_alpha: bool) -> Image.Image:
    if visual is not None:
        return visual
    if composite_alpha and pil_original.mode == "RGB":
        from PIL import JpegImagePlugin, PngImagePlugin

        # The native decoder owns these loaded pixels. This image is only a
        # transient resize/array source; NumPy snapshots Pillow's RGB bytes.
        # Keep the existing conversion for other classes and pairwise loading.
        if type(pil_original) in (JpegImagePlugin.JpegImageFile, PngImagePlugin.PngImageFile):
            return pil_original
    return pil_original.convert("RGB")


def load_context(path: str, max_side: int = 1600, *, composite_alpha: bool = False, frame_index: int = 0, coordinate_frame: str = "native", color_mode: str = "decoded", page_index: int | None = None) -> ImageContext:
    """Load an image into an :class:`ImageContext`.

    Large images are downscaled so per-pixel operations stay fast; the reported
    width/height remain the original dimensions so callers see the true size.
    Extraction retains the existing decoder frame by default. Explicit display
    extraction applies the source EXIF orientation to visual pixels only.
    """
    return _load_context(path, max_side, composite_alpha=composite_alpha, frame_index=frame_index,
                         coordinate_frame=coordinate_frame, color_mode=color_mode, page_index=page_index,
                         ocr_only=False)


def _load_ocr_context(path: str, *, frame_index: int = 0, coordinate_frame: str = "native",
                      color_mode: str = "decoded", page_index: int | None = None) -> _OCRContext:
    """Keep full measured pixels and metadata without unused working arrays."""
    return _load_context(path, 1600, composite_alpha=True, frame_index=frame_index,
                         coordinate_frame=coordinate_frame, color_mode=color_mode, page_index=page_index,
                         ocr_only=True)


def _load_context(path: str, max_side: int, *, composite_alpha: bool, frame_index: int,
                  coordinate_frame: str, color_mode: str, page_index: int | None,
                  ocr_only: bool) -> ImageContext | _OCRContext:
    validate_coordinate_frame(coordinate_frame, frame_index)
    validate_color_mode(color_mode, frame_index)
    validate_page_index(page_index, frame_index, coordinate_frame, color_mode)
    if page_index is not None and not composite_alpha:
        raise ValueError("pairwise loading does not support selected TIFF pages")
    if color_mode != "decoded" and not composite_alpha:
        raise ValueError("pairwise loading does not support ICC color conversion")
    if coordinate_frame == "display" and not composite_alpha:
        raise ValueError("pairwise loading does not support display coordinates")
    check_frame_request(path, frame_index)
    if frame_index and not composite_alpha:
        raise ValueError("pairwise loading does not support selected frames")
    check_color_request(path, color_mode, frame_index)
    source_page = None
    if page_index is not None:
        pil_original, gray_key, source_orientation, source_page = load_tiff_page(path, page_index)
        source_frame = None
    else:
        pil_original = Image.open(path)
    try:
        profile = prepare_icc_source(pil_original) if color_mode == "icc-srgb" else None
        if composite_alpha and page_index is None:
            measured, gray_key, source_orientation, source_frame = load_measured_image(
                pil_original, frame_index, coordinate_frame=coordinate_frame)
            if measured is not pil_original:
                pil_original.close()
                pil_original = measured
        elif not composite_alpha:
            check_image_size(pil_original)
            reject_unverified_encoded_source(pil_original)
            source_frame = prepare_frame(pil_original)
            pil_original.load()
            source_frame = finish_frame(pil_original, source_frame)
            gray_key = None
            source_orientation = None
        visual_source = pil_original
        color_view = None
        if profile is not None:
            # Convert unassociated source samples before alpha matte and any
            # explicit orientation; retain the original image for metadata.
            rgba = visual_rgba(pil_original, gray_key) if has_alpha_data(pil_original) else None
            visual_source = convert_icc_srgb(pil_original, profile, rgba)
            color_view = profile.view()
            gray_key = None
            del rgba
    except Exception:
        pil_original.close()
        raise
    orig_w, orig_h = pil_original.size

    visual = visual_source if profile is not None and not has_alpha_data(visual_source) else None
    view = None
    if composite_alpha and has_alpha_data(visual_source):
        rgba = visual_rgba(visual_source, gray_key)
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
        elif profile is not None or pil_original.mode in ("La", "RGBa"):
            # Associated alpha modes need the supported unassociated RGB view
            # even when every decoded alpha sample is opaque.
            visual = rgba.convert("RGB")
        del rgba, alpha
    if composite_alpha and profile is None and source_frame is None and source_page is None and visual is None:
        # Supported opaque grayscale16 sources retain decoded samples;
        # map the measured raster, not source metadata or pairwise loading.
        visual = gray16_visual_rgb(pil_original)
    if (frame_index or page_index is not None or coordinate_frame == "display") and visual is None:
        # Explicit display or later-frame extraction uses a static RGB raster.
        # In particular, pytesseract may otherwise resave the decoder's GIF
        # or WebP format (lossy or unsupported), or re-encode JPEG pixels. Keep raw frame in pil
        # for metadata/plugins, but pass a format-free RGB view to built-ins.
        visual = pil_original.convert("RGB")
    if coordinate_frame == "display":
        visual = orient_visual(visual, source_orientation)
        # Do not attach the source's orientation to already-oriented pixels
        # when a plugin or OCR encoder saves the static visual raster.
        visual.info.clear()
        orig_w, orig_h = visual.size
        if [orig_w, orig_h] != source_orientation["analyzed_size"]:
            raise ValueError("display transform dimensions do not match source orientation")
    source = dict(path=path, pil=pil_original, width=orig_w, height=orig_h, _visual_pil=visual,
                  image_view=view, source_orientation=source_orientation, source_frame=source_frame,
                  source_page=source_page, color_view=color_view)
    # OCR (including its own recovery passes) uses the full visual PIL raster.
    # Do not resize or compute luma when no other selected module needs them.
    if ocr_only:
        return _OCRContext(**source)

    rgb_pil = _working_rgb_image(pil_original, visual, composite_alpha=composite_alpha)
    longest = max(rgb_pil.size)
    if longest > max_side:
        scale = max_side / longest
        new_size = tuple(max(1, round(side * scale)) for side in rgb_pil.size)
        rgb_pil = rgb_pil.resize(new_size, Image.LANCZOS)

    rgb = np.asarray(rgb_pil, dtype=np.uint8)
    gray = _luma8(rgb)

    return ImageContext(rgb=rgb, gray=gray, **source)
