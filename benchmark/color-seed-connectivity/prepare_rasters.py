"""Prepare the two actual raster sources before replaying frozen plans."""
from PIL import Image
import numpy as np
for name in ("land","mask"):
    im=Image.open("inputs/"+name+".png")
    if name=="mask":
        im=Image.fromarray(np.asarray(im.convert("RGB"))[::4,::4])
    else:
        assert im.mode=="RGBA" and im.getchannel("A").getextrema()==(255,255)
        im=im.convert("RGB")
    im.save("rasters/"+name+".png")
