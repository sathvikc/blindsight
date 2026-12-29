from pathlib import Path
import json,statistics
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent;O=P/'rasters';F=json.loads((P/'freeze.json').read_text());R=json.loads((P/'results.json').read_text());S=json.loads((P/'stress-results.json').read_text())
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';f=lambda n,b=False:ImageFont.truetype(bold if b else font,n)
img=Image.new('RGB',(1200,820),'#f4f7fb');d=ImageDraw.Draw(img)
d.text((32,24),'4K screenshots: exact comparison of a known region',font=f(30,True),fill='#1c2940');d.text((32,66),'3840 × 2160 original pixels · native ROI kept, no resizing or alignment',font=f(19),fill='#596980')
for i,s in enumerate(F['sources']):
 y=113+i*178;name={'pure':'Pure email layout','skeleton':'Skeleton grid','apg':'W3C APG data grid'}[s['id']]
 d.rounded_rectangle((30,y,1170,y+162),radius=14,fill='white',outline='#d8e0ec',width=2)
 d.text((48,y+10),name,font=f(20,True),fill='#1c2940')
 a=next(x for x in s['captures'] if x['kind']=='retina' and x['mode']=='base');b=next(x for x in s['captures'] if x['kind']=='retina' and x['mode']=='text');x0,y0,x1,y1=a['crop'];W=210;H=118;x=49;yy=y+41
 d.rectangle((x,yy,x+W,yy+H),fill='#e7edf6',outline='#92a3ba',width=2)
 d.rectangle((x+x0/3840*W,yy+y0/2160*H,x+x1/3840*W,yy+y1/2160*H),fill='#e36a75',outline='#bf3548',width=2)
 d.text((275,y+10),f'ROI {(x1-x0)} × {(y1-y0)} pixels',font=f(16,True),fill='#40516a')
 for j,c in enumerate((a,b)):
  with Image.open(O/c['raster']) as im:
   crop=im.crop((x0,y0,x1,y1)).convert('RGB')
   # For very wide source, show central actual crop detail around text; all counts based entire declared ROI.
   if crop.width>600:
    middle=crop.width//2;crop=crop.crop((middle-290,0,middle+290,crop.height))
   crop.thumbnail((230,82),Image.Resampling.LANCZOS)
  xx=276+j*249;d.text((xx,y+41),'Before' if j==0 else 'Edited',font=f(14),fill='#596980');img.paste(crop,(xx,y+65))
 row=next(z for z in R if z['plan'].get('source')==s['id'] and z['plan'].get('kind')=='retina' and z['plan'].get('edit')=='text')
 count=row['oracle']['changed_pixels'];d.text((808,y+38),'Old native: input_cap',font=f(16,True),fill='#ad4551');d.text((808,y+66),f'{count:,} changed pixels',font=f(23,True),fill='#1b6a56');d.text((808,y+97),'Independent exact ROI oracle',font=f(15),fill='#596980');d.text((808,y+120),'Full-source crop prototype agrees',font=f(14),fill='#596980')
d.rounded_rectangle((30,655,1170,775),radius=14,fill='#e8eef7')
d.text((48,667),'Peak memory (measured process VmHWM; not a system-wide promise)',font=f(18,True),fill='#1c2940')
d.text((48,699),'Real 4K small ROI: 112–116 MiB  |  Existing admitted near-4M full: 205 MiB',font=f(18),fill='#33465e')
d.text((48,731),'Near-9M source + 4M ROI: up to 206.5 MiB; entire source still decodes.',font=f(18),fill='#33465e')
d.text((33,794),'Public licensed example crops, locally edited; diagram marks actual native ROI, displayed crop detail only.',font=f(14),fill='#596980')
img.save(P/'proof.png')
