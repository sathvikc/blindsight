from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json
P=Path(__file__).resolve().parent;rows=json.loads((P/'summary.json').read_text())['summary']
groups={'Hindi':['census-hin','cms-hin'],'Telugu':['census-tel','cms-tel'],'Arabic':['cms-ara','cdc-ara'],'Spanish':['cdc-spa','irs-spa']}
im=Image.new('RGB',(1280,750),'#f6f8fa');d=ImageDraw.Draw(im)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def f(s,b=False):return ImageFont.truetype(bold if b else font,s)
d.text((45,28),'Known text: explicitly choose local OCR language',font=f(31,True),fill='#172b3a')
d.text((47,74),'Exact observed positive labels / 12 per language | two actual public documents per language',font=f(18),fill='#475569')
colors=['#8999a8','#8b6a2d','#22795c','#115c99'];labels=['Default English','Single selected','Native + English','English + native']
for i,(c,l) in enumerate(zip(colors,labels)):
 x=50+i*300;d.rectangle((x,110,x+22,132),fill=c);d.text((x+31,109),l,font=f(18),fill='#172b3a')
for j,(label,ids) in enumerate(groups.items()):
 y=155+j*133;d.text((47,y+36),label,font=f(23,True),fill='#172b3a')
 rr=[[r for r in rows if r['id']==id] for id in ids]
 for i,c in enumerate(colors):
  n=sum(r[i]['positive_exact_count'] for r in rr);yy=y+i*28
  d.rounded_rectangle((235,yy,235+820*n/12,yy+22),radius=3,fill=c)
  d.text((245+820*n/12,yy-2),f'{n}/12',font=f(18,True),fill='#172b3a')
d.line((48,697,1232,697),fill='#cbd5e1',width=2)
d.text((48,711),'All impossible-label controls correct. Arabic CDC poster missed all six. No general OCR accuracy claim.',font=f(17),fill='#475569')
im.save(P/'proof.png')
