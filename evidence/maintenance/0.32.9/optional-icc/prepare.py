"""Recreate the synthetic tagged fixture using Pillow 13.0.0 and LittleCMS 2.19."""
from pathlib import Path
import struct
import sys
import numpy as np
from PIL import Image, ImageCms

x, y = np.meshgrid(np.arange(24), np.arange(16))
rgb = np.stack([x*10, y*16, (x*23+y*9) % 256], axis=-1).astype(np.uint8)
profile = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
# Freeze the ICC header creation timestamp; sample values and transform are unchanged.
profile[24:36] = struct.pack(">6H", 2026, 12, 28, 0, 0, 0)
Image.fromarray(rgb).save(Path(sys.argv[1]), icc_profile=bytes(profile))
