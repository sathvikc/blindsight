"""Small actual raster crops and exact changed-pixel masks; not a simulated visual."""
from pathlib import Path
import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from measure import rgb
roi=[36,553,134,601];x0,y0,x1,y1=roi;base=rgb('wide')[y0:y1,x0:x1]
rows=json.load(open('exact-color-proof.json'))['exact_masks'];by={r['case']:r for r in rows}
ids=['identical','recolor','hide-label','move'];width,height=4*225,290
out=Image.new('RGB',(width,height),'white');draw=ImageDraw.Draw(out)
font=ImageFont.load_default(size=16);small=ImageFont.load_default(size=13)
draw.text((10,7),'Actual first-button crops (2x nearest-neighbor), then exact native RGB change masks',font=font,fill='black')
for i,id in enumerate(ids):
 x=i*225+12;data=rgb(id)[y0:y1,x0:x1];mask=np.any(data!=base,axis=2)
 draw.text((x,34),id,font=font,fill='black')
 out.paste(Image.fromarray(base).resize((196,96),Image.Resampling.NEAREST),(x,56));draw.rectangle((x-1,55,x+196,152),outline='#bbbbbb')
 # Right-hand panel is a true image, no recoloring except visual mask below.
 out.paste(Image.fromarray(data).resize((196,96),Image.Resampling.NEAREST),(x,157));draw.rectangle((x-1,156,x+196,253),outline='#bbbbbb')
 draw.text((x,260),f"{by[id]['changed_pixels']} changed pixels",font=small,fill='black')
 # Show exact mask as a small, independently measured stipple summary on a separate contact strip.
mask_out=Image.new('RGB',(width,114),'white');md=ImageDraw.Draw(mask_out)
for i,id in enumerate(ids):
 x=i*225+12;mask=np.any(rgb(id)[y0:y1,x0:x1]!=base,axis=2);v=np.zeros((*mask.shape,3),np.uint8);v[:]=245;v[mask]=[196,28,35]
 md.text((x,3),'Exact mask',font=small,fill='black');mask_out.paste(Image.fromarray(v).resize((196,96),Image.Resampling.NEAREST),(x,18))
final=Image.new('RGB',(width,height+114),'white');final.paste(out,(0,0));final.paste(mask_out,(0,height));final.save('contact-sheet.png',optimize=True)
