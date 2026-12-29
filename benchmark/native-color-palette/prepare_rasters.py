"""Explicit opaque decoded PNGs for the original photo and dither sample, no resizing."""
from PIL import Image
for name,ext in [("photo","jpg"),("dither","png")]:
    im=Image.open("inputs/"+name+"."+ext)
    assert im.width*im.height<=4_000_000 and max(im.size)<=4096
    im.convert("RGB").save("rasters/"+name+".png")
