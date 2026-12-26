"""Strict, bounded later APNG selection without Pillow's animation compositor."""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import struct
import zlib

import numpy as np
from PIL import Image

from .animation import MAX_FRAME_INDEX, MAX_FRAME_WORK_PIXELS, MAX_SELECTED_SOURCE_BYTES

_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_APNG_CANVAS_PIXELS = 4_000_000
MAX_APNG_CHUNKS = 16_384
MAX_APNG_FRAMES = 4_096
_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


@dataclass
class _Frame:
    width: int
    height: int
    x: int
    y: int
    numerator: int
    denominator: int
    disposal: int
    blend: int
    idat: bool
    data: list[bytes]


def _invalid(reason):
    return ValueError("unsupported selected APNG: " + reason)


def _chunk(tag, payload):
    return (struct.pack(">I", len(payload)) + tag + payload
            + struct.pack(">I", zlib.crc32(tag + payload) & 0xffffffff))


def _parse(raw: bytes):
    """Validate the bounded container; do not decode unselected frame pixels."""
    if len(raw) > MAX_SELECTED_SOURCE_BYTES or not raw.startswith(_SIGNATURE):
        raise _invalid("source byte cap or signature")
    offset, sequence, chunks = 8, 0, 0
    header = palette = transparency = actl = exif = None
    frames: list[_Frame] = []
    saw_idat = idat_ended = ended = False
    poster = False
    poster_data = 0
    while offset < len(raw):
        chunks += 1
        if chunks > MAX_APNG_CHUNKS or len(raw) - offset < 12:
            raise _invalid("chunk cap or truncated header")
        length = struct.unpack_from(">I", raw, offset)[0]
        tag = raw[offset + 4:offset + 8]
        end = offset + 12 + length
        if (end > len(raw) or any(not (65 <= c <= 90 or 97 <= c <= 122) for c in tag)
                or not 65 <= tag[2] <= 90):
            raise _invalid("invalid chunk length or type")
        payload = raw[offset + 8:end - 4]
        if zlib.crc32(tag + payload) & 0xffffffff != struct.unpack_from(">I", raw, end - 4)[0]:
            raise _invalid("chunk CRC mismatch")
        offset = end
        if header is None:
            if tag != b"IHDR" or length != 13:
                raise _invalid("missing IHDR")
            w, h, depth, kind, comp, filter_mode, interlace = struct.unpack(">IIBBBBB", payload)
            if (not 0 < w*h <= MAX_APNG_CANVAS_PIXELS or depth != 8 or kind not in _CHANNELS
                    or comp or filter_mode or interlace):
                raise _invalid("canvas, sample depth, color type or interlace outside supported scope")
            header = payload
            continue
        if saw_idat and tag != b"IDAT":
            idat_ended = True
        if tag == b"IHDR":
            raise _invalid("duplicate IHDR")
        if tag == b"PLTE":
            if saw_idat or palette is not None or transparency is not None or kind in (0, 4) or not (0 < length <= 768 and length % 3 == 0):
                raise _invalid("invalid palette")
            palette = payload
        elif tag == b"tRNS":
            if (saw_idat or transparency is not None or kind in (4, 6)
                    or (kind == 0 and (length != 2 or int.from_bytes(payload, "big") > 255))
                    or (kind == 2 and (length != 6 or any(payload[i] for i in (0, 2, 4))))
                    or (kind == 3 and (palette is None or not 0 < length <= len(palette)//3))):
                raise _invalid("invalid or late transparency")
            transparency = payload
        elif tag == b"eXIf":
            if exif is not None:
                raise _invalid("duplicate EXIF chunk")
            exif = b"Exif\0\0" + payload
        elif tag == b"acTL":
            if saw_idat or actl is not None or frames or length != 8:
                raise _invalid("invalid animation control")
            actl = struct.unpack(">II", payload)
            if not 0 < actl[0] <= MAX_APNG_FRAMES:
                raise _invalid("animation frame count cap")
        elif tag == b"fcTL":
            if actl is None or length != 26 or (frames and not frames[-1].data):
                raise _invalid("invalid frame control or missing preceding payload")
            seq, fw, fh, x, y, num, den, dispose, blend = struct.unpack(">IIIIIHHBB", payload)
            if (seq != sequence or not 0 < fw <= w or not 0 < fh <= h
                    or x + fw > w or y + fh > h or dispose > 2 or blend > 1):
                raise _invalid("frame sequence, bounds, disposal or blend")
            sequence += 1
            use_idat = not saw_idat
            if use_idat and (frames or (fw, fh, x, y) != (w, h, 0, 0)):
                raise _invalid("first IDAT animation frame must cover canvas")
            if len(frames) >= actl[0]:
                raise _invalid("more frames than declared")
            frames.append(_Frame(fw, fh, x, y, num, den or 100, dispose, blend, use_idat, []))
        elif tag == b"IDAT":
            if actl is None or idat_ended or (kind == 3 and palette is None):
                raise _invalid("missing, misplaced or nonconsecutive IDAT")
            if not saw_idat:
                poster = not frames
            saw_idat = True
            if poster:
                poster_data += length
            elif not frames or not frames[0].idat or len(frames) != 1:
                raise _invalid("invalid IDAT frame")
            else:
                frames[0].data.append(payload)
        elif tag == b"fdAT":
            if (not saw_idat or not frames or frames[-1].idat or length < 4
                    or struct.unpack_from(">I", payload)[0] != sequence):
                raise _invalid("frame data sequence or order")
            sequence += 1
            frames[-1].data.append(payload[4:])
        elif tag == b"IEND":
            if length or offset != len(raw):
                raise _invalid("invalid IEND or trailing bytes")
            ended = True
            break
        elif 65 <= tag[0] <= 90:
            # Unknown critical chunks can change pixel interpretation.
            raise _invalid("unknown critical chunk")
    if (not ended or not saw_idat or actl is None or len(frames) != actl[0]
            or not frames or any(not f.data or not sum(map(len, f.data)) for f in frames)
            or (poster and not poster_data)):
        raise _invalid("incomplete animation or inconsistent frame count")
    return header, palette, transparency, actl, poster, frames, exif


def _decode_subframe(header, palette, transparency, frame):
    """Decode only the validated noninterlaced 8-bit subframe as a still PNG."""
    stride = frame.width * _CHANNELS[header[9]] + 1
    expected = stride * frame.height
    packed = b"".join(frame.data)
    try:
        decompressor = zlib.decompressobj()
        scanlines = decompressor.decompress(packed, expected + 1)
    except zlib.error as exc:
        raise _invalid("invalid compressed frame data") from exc
    if (len(scanlines) != expected or not decompressor.eof or decompressor.unused_data
            or decompressor.unconsumed_tail or any(v > 4 for v in scanlines[::stride])):
        raise _invalid("frame scanline size, filter or compressed stream boundary")
    del scanlines
    still = [_SIGNATURE, _chunk(b"IHDR", struct.pack(">II", frame.width, frame.height) + header[8:])]
    if palette is not None:
        still.append(_chunk(b"PLTE", palette))
    if transparency is not None:
        still.append(_chunk(b"tRNS", transparency))
    still.extend(_chunk(b"IDAT", data) for data in frame.data)
    still.append(_chunk(b"IEND", b""))
    try:
        with Image.open(BytesIO(b"".join(still))) as image:
            image.load()
            if image.size != (frame.width, frame.height):
                raise _invalid("decoded subframe size changed")
            if header[9] == 3 and (image.mode != "P" or image.getextrema()[1] >= len(palette)//3):
                raise _invalid("palette index outside declared entries")
            return np.asarray(image.convert("RGBA"), dtype=np.uint8).copy()
    except (OSError, SyntaxError) as exc:
        raise _invalid("subframe PNG decode failed") from exc


def decode_apng(raw: bytes, index: int):
    """Return selected composited encoded RGBA canvas and raw scope.

    Strict subset: no partial-alpha OVER across an already nontransparent
    pixel anywhere in the selected prefix. Reject rather than pick a rounding
    model that other decoders may not reproduce.
    """
    if type(index) is not int or not 0 <= index <= MAX_FRAME_INDEX:
        raise _invalid("frame_index cap")
    header, palette, transparency, (count, loop), poster, frames, exif = _parse(raw)
    w, h = struct.unpack_from(">II", header)
    if w*h*(index+1) > MAX_FRAME_WORK_PIXELS:
        raise _invalid("selected-frame cumulative canvas pixel cap exceeded")
    animation_index = index - int(poster)
    if not 0 <= animation_index < count:
        raise _invalid("requested index is outside the animation, or is a fallback image")
    canvas = np.zeros((h, w, 4), dtype=np.uint8)
    for i, frame in enumerate(frames[:animation_index + 1]):
        pixels = _decode_subframe(header, palette, transparency, frame)
        target = canvas[frame.y:frame.y+frame.height, frame.x:frame.x+frame.width]
        saved = target.copy() if i < animation_index and frame.disposal == 2 and i else None
        if frame.blend == 0:
            target[:] = pixels
        else:
            source_alpha, destination_alpha = pixels[:, :, 3], target[:, :, 3]
            if np.any((source_alpha != 0) & (source_alpha != 255) & (destination_alpha != 0)):
                raise _invalid("partial-alpha OVER on nontransparent destination")
            take_source = source_alpha != 0
            target[take_source] = pixels[take_source]
        if i == animation_index:
            break
        if frame.disposal == 1 or (frame.disposal == 2 and i == 0):
            target[:] = 0
        elif saved is not None:
            target[:] = saved
    selected = Image.fromarray(canvas)
    if exif is not None:
        selected.info["exif"] = exif
    scope = {
        "format": "APNG", "animation_status": "animated",
        "decoder_frame_index": index, "animation_frame_index": animation_index,
        "frame_role": "animation-frame", "has_default_image": poster,
        "decoder_frame_count": count + int(poster),
        "duration_ms": frame.numerator * 1000 / frame.denominator,
        "loop_field": loop, "loop_field_kind": "apng-num-plays",
    }
    return selected, scope
