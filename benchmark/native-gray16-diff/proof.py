"""Show the actual crop's unchanged RGB8 proxy and exact 16-bit change mask."""
from pathlib import Path
import sys
import cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont

root=Path(sys.argv[1]); output=Path(sys.argv[2])
a=cv2.imread(str(root/'wood_floor.png'),cv2.IMREAD_UNCHANGED)[0:64,0:64]
b=cv2.imread(str(root/'wood_floor-sub-code-local-edit.png'),cv2.IMREAD_UNCHANGED)[0:64,0:64]
reduced=lambda v:((v.astype(np.uint32)+128)//257).astype(np.uint8)
assert np.array_equal(reduced(a),reduced(b))
mask=a!=b;assert mask.sum()==256
can=Image.new('RGB',(812,360),'#f4f4f2');d=ImageDraw.Draw(can)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
bold=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20)
d.text((15,10),'A 16-bit change invisible in an 8-bit preview',font=bold,fill='#172337')
for j,(label,img) in enumerate([('Original 8-bit preview',Image.fromarray(reduced(a))),('Edited 8-bit preview',Image.fromarray(reduced(b))),('Exact change mask',Image.fromarray((mask*255).astype(np.uint8)))]):
    x=15+j*263
    d.text((x,45),label,font=font,fill='#172337')
    can.paste(img.resize((256,256),Image.Resampling.NEAREST),(x,70))
d.text((15,337),'64×64 source crop shown at 4× scale · 256 changed unsigned samples · Poly Haven CC0',font=font,fill='#172337')
can.save(output)
