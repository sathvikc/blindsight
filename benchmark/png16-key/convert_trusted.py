"""Optional, caller-owned conversion of trusted still 16-bit keyed PNG.

Not a production BlindSight API, full PNG validator, or security sandbox.
It creates a deliberately reduced 8-bit RGBA copy (no source metadata).
"""
from pathlib import Path
import struct
import subprocess
import sys
import zlib

import numpy as np
from PIL import Image

CAP_BYTES = 32 * 1024 * 1024
CAP_PIXELS = 16_000_000


def check_header(path):
    # Bound metadata traversal before handing a trusted file to the external
    # decoder. Only inspect relevant header records; no custom pixel decoder.
    data = path.read_bytes()
    if len(data) > CAP_BYTES or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a bounded PNG")
    pos = 8
    key = idat = False
    for index in range(4096):
        if pos + 12 > len(data):
            raise ValueError("truncated PNG chunk")
        n, tag = struct.unpack_from(">I4s", data, pos)
        stop = pos + 12 + n
        if stop > len(data):
            raise ValueError("PNG chunk outside file")
        body = data[pos + 8:pos + 8 + n]
        if index == 0:
            if tag != b"IHDR" or n != 13:
                raise ValueError("missing PNG IHDR")
            w,h,depth,ctype,compression,filtering,interlace = struct.unpack(">2I5B", body)
            if depth != 16 or ctype not in (0,2) or compression or filtering or interlace not in (0,1):
                raise ValueError("only still 16-bit gray/RGB keyed PNG")
            if not (0 < w <= 8192 and 0 < h <= 8192 and w*h <= CAP_PIXELS):
                raise ValueError("PNG raster limit")
        elif tag == b"IHDR":
            raise ValueError("duplicate PNG header")
        if tag in (b"acTL", b"fcTL", b"fdAT"):
            raise ValueError("APNG is not supported")
        if tag in (b"IHDR", b"tRNS"):
            if zlib.crc32(tag + body) & 0xffffffff != struct.unpack_from(">I", data, stop-4)[0]:
                raise ValueError("invalid PNG metadata CRC")
        if tag == b"tRNS":
            if key or idat or n != (2 if ctype == 0 else 6):
                raise ValueError("invalid PNG transparency key")
            key = True
        if tag == b"IDAT":
            if not key:
                raise ValueError("missing pre-IDAT tRNS")
            idat = True
        if tag == b"IEND":
            if n or stop != len(data) or not idat:
                raise ValueError("invalid PNG end")
            return w,h
        pos = stop
    raise ValueError("PNG metadata limit")


def convert(source, destination):
    source = Path(source).resolve()
    destination = Path(destination).resolve()
    if source == destination or destination.exists():
        raise ValueError("choose a new output path")
    if source.stat().st_size > CAP_BYTES:
        raise ValueError("source byte limit")
    w,h = check_header(source)
    p = subprocess.run(
        ["magick", "-regard-warnings", "-limit", "thread", "1",
         "-limit", "memory", "128MiB", "-limit", "map", "256MiB",
         "-limit", "disk", "0", "PNG:" + str(source),
         "-alpha", "on", "-depth", "16", "-endian", "MSB", "rgba:-"],
        capture_output=True, timeout=30, check=True)
    if p.stderr or len(p.stdout) != 8*w*h:
        raise ValueError("external decoder diagnostic or unexpected raster")
    rgba16 = np.frombuffer(p.stdout,dtype=">u2").reshape(h,w,4)
    if not np.all((rgba16[:,:,3]==0)|(rgba16[:,:,3]==65535)):
        raise ValueError("expected binary alpha")
    rgba8=(rgba16>>8).astype(np.uint8)
    Image.fromarray(rgba8).save(destination,format="PNG")


if __name__=="__main__":
    convert(*sys.argv[1:])
