from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import json
f='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';b='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
font=lambda n,bold=False:ImageFont.truetype(b if bold else f,n)
im=Image.new('RGB',(1050,690),'#f8fafc');d=ImageDraw.Draw(im);d.text((30,24),'Exact pixels, not look-alike objects',font=font(32,True),fill='#152238')
d.text((30,68),'Gnometris · public-domain source · native 24 × 23 pixel query',font=font(18),fill='#475569')
r={x['id']:x for x in json.load(open('comparison.json'))};q=Image.open('inputs/gnometris-cyan-query.png').convert('RGB').resize((96,92),Image.Resampling.NEAREST);im.paste(q,(35,115));d.text((147,134),'Query patch',font=font(22,True),fill='#152238');d.text((147,169),'Search every native position',font=font(17),fill='#475569')
crop=(236,450,310,525)
for i,k in enumerate(('gnometris-cyan','gnometris-cyan-edit')):
 rec=r[k];x=30+i*510;y=240;source='sources/gnometris.png'if i==0 else 'inputs/gnometris-cyan-edited.png';a=Image.open(source).convert('RGB').crop(crop).resize((296,300),Image.Resampling.NEAREST);im.paste(a,(x,y));d.text((x,211),'Original screenshot'if i==0 else 'One RGB channel changed by 1',font=font(20,True),fill='#152238')
 exact={tuple(m)for m in rec['bounded']['boxes']}
 for m in rec['old']['matches']:
  box=tuple(m['box_pixels']);coords=[x+4*(box[0]-crop[0]),y+4*(box[1]-crop[1]),x+4*(box[2]-crop[0])-1,y+4*(box[3]-crop[1])-1];col='#22c55e'if box in exact else '#f59e0b';d.rectangle(coords,outline=col,width=3)
 if i:
  edt=json.load(open('derived-freeze.json'));p=next(e['edit_xy']for e in edt if e['id']==k);xx=x+4*(p[0]-crop[0]);yy=y+4*(p[1]-crop[1]);d.rectangle((xx-4,yy-4,xx+7,yy+7),outline='#f43f5e',width=2);d.line((xx+8,yy+3,x+302,y+180),fill='#f43f5e',width=2);d.text((x+307,y+168),'edited',font=font(16),fill='#be123c')
 d.text((x,553),f'{len(exact)} exact  |  {len(rec["old"]["matches"])} appearance witnesses',font=font(18,True),fill='#152238')
d.rectangle((30,595,48,613),outline='#22c55e',width=3);d.text((57,593),'Exact match',font=font(16),fill='#334155');d.rectangle((205,595,223,613),outline='#f59e0b',width=3);d.text((232,593),'Appearance match only',font=font(16),fill='#334155')
d.text((30,631),'Actual measured boxes. The old appearance method is not wrong: it answers a different question.',font=font(17),fill='#475569')
im.save('proof.png')
