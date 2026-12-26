"""Make a tiny original RGB patch with a deliberately swapped matrix profile."""
from pathlib import Path
import struct
from PIL import Image, ImageCms

profile = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
count = struct.unpack_from(">I", profile, 128)[0]
tags = {bytes(profile[pos:pos+4]): pos+4 for pos in range(132, 132+12*count, 12)}
for red, green in ((b"rXYZ",b"gXYZ"),(b"rTRC",b"gTRC")):
    x, y = tags[red], tags[green]
    profile[x:x+8], profile[y:y+8] = profile[y:y+8], profile[x:x+8]
profile[84:100] = b"\0"*16
Image.new("RGB",(64,48),(153,0,0)).save(Path(__file__).with_name("swapped.png"),icc_profile=bytes(profile))
