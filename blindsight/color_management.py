"""Explicit, bounded embedded RGB/gray ICC conversion to 8-bit sRGB.

The default decoded color view never calls this module's profile transform.
This is a narrow header/profile check, not a complete codec or ICC validator.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from io import BytesIO
import os
import struct
import zlib
from typing import Any

from PIL import Image

MAX_COLOR_SOURCE_BYTES = 32 * 1024 * 1024
MAX_COLOR_PIXELS = 16_000_000
MAX_COLOR_SIDE = 8192
MAX_ICC_BYTES = 1024 * 1024
_MAX_PNG_CHUNKS = 16384
_MAX_ICC_TAGS = 128
_ICC_APP2 = b"ICC_PROFILE\0"


def validate_color_mode(value: str, frame_index: int = 0) -> None:
    if type(value) is not str or value not in ("decoded", "icc-srgb"):
        raise ValueError("color_mode must be decoded or icc-srgb")
    if value == "icc-srgb" and frame_index != 0:
        raise ValueError("icc-srgb supports still images only")


def check_color_request(path, color_mode: str, frame_index: int = 0) -> None:
    validate_color_mode(color_mode, frame_index)
    if color_mode == "icc-srgb" and os.path.getsize(path) > MAX_COLOR_SOURCE_BYTES:
        raise ValueError("icc-srgb source byte cap exceeded")


@dataclass(frozen=True)
class _Profile:
    data: bytes
    space: str
    version: int
    opened: Any = None

    def view(self) -> dict:
        return {"method": "embedded-icc-matrix-to-srgb",
                "source_color_space": self.space, "output_color_space": "sRGB",
                "rendering_intent": "relative-colorimetric", "profile_version_major": self.version,
                "profile_bytes": len(self.data)}


def _jpeg_profile(image: Image.Image) -> bytes:
    """Verify the bounded decoder-exposed pre-scan ICC APP2 sequence."""
    fragments: dict[int, bytes] = {}
    count = None
    total = 0
    for marker, payload in getattr(image, "applist", ()):
        if marker != "APP2" or not payload.startswith(b"ICC_PROFILE"):
            continue
        if not payload.startswith(_ICC_APP2) or len(payload) <= 14:
            raise ValueError("invalid JPEG ICC APP2 header")
        seq, declared = payload[12:14]
        if not 1 <= seq <= declared or (count is not None and count != declared) or seq in fragments:
            raise ValueError("invalid or duplicate JPEG ICC APP2 sequence")
        count = declared
        piece = payload[14:]
        total += len(piece)
        if total > MAX_ICC_BYTES:
            raise ValueError("embedded ICC profile byte cap exceeded")
        fragments[seq] = piece
    if count is None:
        raise ValueError("icc-srgb requires an embedded ICC profile")
    if len(fragments) != count:
        raise ValueError("incomplete JPEG ICC APP2 sequence")
    return b"".join(fragments[i] for i in range(1, count + 1))


def _decompress_iccp(payload: bytes) -> bytes:
    name, separator, tail = payload.partition(b"\0")
    if (not separator or not 1 <= len(name) <= 79 or name.startswith(b" ")
            or name.endswith(b" ") or b"  " in name
            or any(c < 32 or 127 <= c <= 160 for c in name)
            or not tail or tail[0] != 0):
        raise ValueError("invalid PNG iCCP header")
    try:
        dec = zlib.decompressobj()
        profile = dec.decompress(tail[1:], MAX_ICC_BYTES + 1)
    except zlib.error as exc:
        raise ValueError("invalid PNG iCCP compression") from exc
    if len(profile) > MAX_ICC_BYTES or dec.unconsumed_tail:
        raise ValueError("embedded ICC profile byte cap exceeded")
    if not dec.eof or dec.unused_data or not profile:
        raise ValueError("truncated or trailing PNG iCCP compression")
    return profile


def _png_profile(image: Image.Image) -> bytes:
    """Check one pre-PLTE/pre-IDAT iCCP and disallow conflicting color/frame metadata.

    Scan only chunk headers and bounded ICC bytes; skip raster payloads.
    Verify IHDR/iCCP CRCs and framing, not every image chunk or compressed pixel.
    """
    fp = getattr(image, "fp", None)
    if fp is None:
        raise ValueError("PNG source metadata unavailable")
    position = fp.tell()
    try:
        fp.seek(0, 2)
        size = fp.tell()
        if size > MAX_COLOR_SOURCE_BYTES:
            raise ValueError("icc-srgb source byte cap exceeded")
        fp.seek(0)
        if fp.read(8) != b"\x89PNG\r\n\x1a\n":
            raise ValueError("invalid PNG header")
        profile = None
        idat = False
        seen_palette = False
        for index in range(_MAX_PNG_CHUNKS):
            head = fp.read(8)
            if len(head) != 8:
                raise ValueError("truncated PNG chunk header")
            length, name = struct.unpack(">I4s", head)
            if length + 4 > size - fp.tell():
                raise ValueError("PNG chunk outside source bounds")
            if index == 0 and (name != b"IHDR" or length != 13):
                raise ValueError("invalid PNG IHDR")
            if name == b"IHDR":
                if index != 0:
                    raise ValueError("duplicate PNG IHDR")
                payload = fp.read(length)
                checksum = fp.read(4)
                if int.from_bytes(checksum, "big") != zlib.crc32(name + payload) & 0xffffffff:
                    raise ValueError("invalid PNG IHDR checksum")
                w, h = struct.unpack_from(">II", payload)
                if (w, h) != image.size or payload[8] != 8 or payload[9] not in (0, 2, 3, 4, 6):
                    raise ValueError("icc-srgb supports 8-bit PNG samples only")
                continue
            if name in (b"sRGB", b"cICP"):
                # Explicit ICC-only mode refuses alternate/conflicting PNG
                # color selectors rather than guessing renderer precedence.
                raise ValueError("icc-srgb does not accept PNG sRGB or cICP chunks")
            if name == b"acTL":
                raise ValueError("icc-srgb supports still images only")
            if name == b"iCCP":
                if seen_palette or idat or profile is not None:
                    raise ValueError("late or duplicate PNG iCCP")
                if length > MAX_ICC_BYTES + 65536:
                    raise ValueError("PNG iCCP compressed byte cap exceeded")
                payload = fp.read(length)
                checksum = fp.read(4)
                if int.from_bytes(checksum, "big") != zlib.crc32(name + payload) & 0xffffffff:
                    raise ValueError("invalid PNG iCCP checksum")
                profile = _decompress_iccp(payload)
                continue
            if name == b"PLTE":
                seen_palette = True
            if name == b"IDAT":
                idat = True
            fp.seek(length + 4, 1)
            if name == b"IEND":
                if length or not idat or fp.tell() != size:
                    raise ValueError("invalid PNG IEND framing")
                if profile is None:
                    raise ValueError("icc-srgb requires an embedded ICC profile")
                return profile
        raise ValueError("PNG metadata chunk cap exceeded")
    finally:
        fp.seek(position)


def _bounded_profile(data: bytes, mode: str) -> _Profile:
    if len(data) < 132 or len(data) > MAX_ICC_BYTES:
        raise ValueError("invalid embedded ICC profile length")
    if struct.unpack_from(">I", data)[0] != len(data) or data[36:40] != b"acsp":
        raise ValueError("invalid embedded ICC profile header")
    version = data[8]
    if version not in (2, 4) or data[12:16] not in (b"mntr", b"scnr", b"spac"):
        raise ValueError("unsupported ICC version or profile class")
    expected = {"RGB": b"RGB ", "RGBA": b"RGB ", "P": b"RGB ",
                "L": b"GRAY", "LA": b"GRAY"}.get(mode)
    if expected is None or data[16:20] != expected or data[20:24] not in (b"XYZ ", b"Lab "):
        raise ValueError("ICC profile color space does not match supported decoded samples")
    count = struct.unpack_from(">I", data, 128)[0]
    end = 132 + 12 * count
    if not 1 <= count <= _MAX_ICC_TAGS or end > len(data):
        raise ValueError("invalid ICC tag table")
    names = set()
    spans = set()
    for i in range(count):
        name, offset, length = struct.unpack_from(">4sII", data, 132 + 12 * i)
        if name in names or offset < end or offset % 4 or length < 8 or length > len(data) - offset:
            raise ValueError("invalid ICC tag bounds or duplicate tag")
        if name[:3] in (b"A2B", b"B2A", b"D2B", b"B2D"):
            raise ValueError("icc-srgb does not accept ICC lookup-table transforms")
        names.add(name)
        spans.add((offset, offset + length))
    # Tags may share an identical data block, but not partial overlaps.
    ordered = sorted(spans)
    if any(b[0] < a[1] for a, b in zip(ordered, ordered[1:])):
        raise ValueError("overlapping ICC tag data")
    return _Profile(data, expected.decode("ascii").strip(), version)


def prepare_icc_source(image: Image.Image) -> _Profile:
    """Validate a still source and matching ICC before visual pixel loading."""
    w, h = image.size
    if max(w, h) > MAX_COLOR_SIDE or w * h > MAX_COLOR_PIXELS:
        raise ValueError("icc-srgb decoded pixel cap exceeded")
    if image.format not in ("JPEG", "PNG") or getattr(image, "is_animated", False):
        raise ValueError("icc-srgb supports still JPEG and 8-bit PNG only")
    if image.mode not in ("RGB", "RGBA", "P", "L", "LA"):
        raise ValueError("icc-srgb supports embedded RGB/gray matrix profiles only")
    if image.format == "JPEG" and image.mode not in ("RGB", "L"):
        raise ValueError("unsupported JPEG color samples for icc-srgb")
    raw = _jpeg_profile(image) if image.format == "JPEG" else _png_profile(image)
    if image.info.get("icc_profile") != raw:
        raise ValueError("decoder ICC profile does not match source metadata")
    profile = _bounded_profile(raw, image.mode)
    # Verify actual CMS support before decoding the potentially large raster.
    return replace(profile, opened=_open_matrix_profile(profile))


def _open_matrix_profile(profile: _Profile):
    try:
        from PIL import ImageCms, features
    except ImportError as exc:
        raise ValueError("icc-srgb requires Pillow ImageCms with LittleCMS") from exc
    if not features.check("littlecms2"):
        raise ValueError("icc-srgb requires Pillow ImageCms with LittleCMS")
    try:
        opened = ImageCms.ImageCmsProfile(BytesIO(profile.data))
        if (not opened.profile.is_matrix_shaper
                or opened.profile.xcolor_space.strip() != profile.space):
            raise ValueError("icc-srgb supports matrix-shaper RGB/gray ICC profiles only")
        if ImageCms.isIntentSupported(opened, ImageCms.Intent.RELATIVE_COLORIMETRIC,
                                      ImageCms.Direction.INPUT) != 1:
            raise ValueError("ICC relative-colorimetric input transform unavailable")
        return opened
    except (ImageCms.PyCMSError, OSError, AttributeError) as exc:
        raise ValueError("embedded ICC profile cannot be converted to sRGB") from exc


def convert_icc_srgb(image: Image.Image, profile: _Profile,
                     rgba: Image.Image | None = None) -> Image.Image:
    """Transform unassociated RGB/gray samples, retaining exact decoded alpha.

    The caller composites over white after this step, and retains source
    metadata separately. No monitor lookup, model, network or fallback.
    """
    if image.info.get("icc_profile") != profile.data:
        raise ValueError("decoder ICC profile changed during image load")
    from PIL import ImageCms

    try:
        # Palette transparency needs an RGBA expansion first. Do not transform
        # alpha or matte in the source profile. Gray/LA keeps its L samples.
        samples = image.convert("L") if profile.space == "GRAY" else (
            rgba.convert("RGB") if rgba is not None else image.convert("RGB"))
        converted = ImageCms.profileToProfile(
            samples, profile.opened, ImageCms.createProfile("sRGB"),
            renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
            outputMode="RGB")
    except (ImageCms.PyCMSError, OSError, AttributeError) as exc:
        raise ValueError("embedded ICC profile cannot be converted to sRGB") from exc
    if rgba is not None:
        converted.putalpha(rgba.getchannel("A"))
    converted.info.clear()
    return converted
