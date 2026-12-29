"""Generate public synthetic PNG orientation cases for the recovery benchmark."""
from pathlib import Path
import struct
import sys
import zlib

import numpy as np
from PIL import Image


def _chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def _exif(code):
    e = Image.Exif()
    e[274] = code
    return e.tobytes()


def _png_parts():
    pixels = np.zeros((16, 32, 3), dtype=np.uint8)
    pixels[:8, :16] = (255, 0, 0)
    pixels[:8, 16:] = (0, 255, 0)
    pixels[8:, :16] = (0, 0, 255)
    pixels[8:, 16:] = (255, 255, 255)
    header = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">2I5B", 32, 16, 8, 2, 0, 0, 0))
    compressed = zlib.compress(b"".join(b"\0" + row.tobytes() for row in pixels))
    return header, compressed, _chunk(b"IEND", b""), pixels


def _file(tmp_path, variant, code=6):
    head, data, end, pixels = _png_parts()
    e = _chunk(b"eXIf", _exif(code)[6:])
    other = _chunk(b"eXIf", _exif(3 if code != 3 else 6)[6:])
    legacy = _chunk(b"tEXt", b"exif\0" + _exif(3 if code != 3 else 6))
    bad_crc = e[:-1] + bytes([e[-1] ^ 1])
    idat = _chunk(b"IDAT", data)
    choices = {
        "early": e + idat,
        "legacy-late": idat + e,
        "no-exif": idat,
        "legacy-text-only": _chunk(b"tEXt", b"exif\0" + _exif(code)) + idat,
        "text-before-exif": legacy + e + idat,
        "early-duplicate": e + other + idat,
        "early-same": e + e + idat,
        "late-duplicate": e + idat + other,
        "late-same": e + idat + e,
        "between-idat": idat + e + _chunk(b"IDAT", b""),
        "bad-crc-early": bad_crc + idat,
        "bad-crc-late": idat + bad_crc,
        "text-overrides-early": e + legacy + idat,
        "text-overrides-late": e + idat + legacy,
        "text-not-exif": e + idat + _chunk(b"tEXt", b"exif\0garbage"),
    }
    path = tmp_path / "source.png"
    path.write_bytes(head + choices[variant] + end)
    return path, pixels




VARIANTS = ["early", "legacy-late", "no-exif", "early-duplicate", "early-same",
            "late-duplicate", "late-same", "between-idat", "bad-crc-early",
            "bad-crc-late", "text-overrides-early", "text-overrides-late", "text-not-exif"]

if __name__ == "__main__":
    root = Path(sys.argv[1])
    for variant in VARIANTS:
        directory = root / variant
        directory.mkdir(parents=True, exist_ok=True)
        _file(directory, variant)
