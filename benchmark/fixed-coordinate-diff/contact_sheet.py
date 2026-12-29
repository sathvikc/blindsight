"""Actual rendered input detail and exact original-pixel masks; display scaling only."""
import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from measure import load
base=load('base');x0,y0,x1,y1=27,82,185,129;base=base[y0:y1,x0:x1];proof={r['case']:r for r in json.load(open('proof.json'))['cases']}
ids=['character','one-pixel-line','focused'];w=3*340;h=397;image=Image.new('RGB',(w,h),'white');draw=ImageDraw.Draw(image);font=ImageFont.load_default(size=15);small=ImageFont.load_default(size=13)
draw.text((10,8),'GOV.UK text input: actual left detail (2x), exact mask; counts are from the full native image',font=font,fill='black')
for i,id in enumerate(ids):
 x=i*340+10;changed=load(id)[y0:y1,x0:x1];m=np.any(changed!=base,axis=2);mask=np.full((*m.shape,3),245,np.uint8);mask[m]=[196,28,35]
 draw.text((x,31),f'{id} - {proof[id]["full"]["changed_pixels"]:,} changed pixels',font=font,fill='black')
 for j,(name,raster) in enumerate([('Before',base),('After',changed),('Exact mask',mask)]):
  y=63+j*114;region=Image.fromarray(raster).resize((316,94),Image.Resampling.NEAREST);image.paste(region,(x,y));draw.rectangle((x,y,x+315,y+93),outline='#cccccc');draw.text((x,y-15),name,font=small,fill='#333333')
image.save('contact-sheet.png',optimize=True)
