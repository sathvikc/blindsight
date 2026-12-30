"""Recreate the frozen 4M and 9M disconnected RGB fixture bytes locally."""
from pathlib import Path
from PIL import Image
import hashlib, numpy as np
P=Path(__file__).resolve().parent; R=P/'controls';R.mkdir(exist_ok=True)
for id,w,h in [('fragmented-9m',4000,2250),('fragmented-4m',2000,2000)]:
    rgb=np.zeros((h,w,3),np.uint8);rgb[::2,::2]=255
    f=R/(id+'.png');Image.fromarray(rgb).save(f)
    print(f.name,hashlib.sha256(f.read_bytes()).hexdigest())
