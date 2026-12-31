"""Regenerate the two bounded low-bit decode-core resource controls."""
from pathlib import Path
import zlib, struct
root = Path("fixtures")
root.mkdir(exist_ok=True)
def chunk(kind, data):
    return struct.pack("!I", len(data)) + kind + data + struct.pack("!I", zlib.crc32(kind + data)&0xffffffff)
for name, width, height in [("near-query",8,8),("near-reference",4096,1953),("near-viewport",1600,1250)]:
    raw = (b"\0"+bytes((width+3)//4))*height
    (root/(name+".png")).write_bytes(b"\x89PNG\r\n\x1a\n"
        +chunk(b"IHDR",struct.pack("!2I5B",width,height,2,0,0,0,0))
        +chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b""))
