"""Measured feasibility timing; hypothetical one-transcript path, not shipped batch."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import json,statistics
P=Path(__file__).resolve().parent
rows=[r for r in json.loads((P/'results.json').read_text()) if r['kind']=='public_real_source']
im=Image.new('RGB',(1080,675),'#f7f8fa');d=ImageDraw.Draw(im)
regular='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def txt(x,y,s,z=18,b=False,color='#253342'):d.text((x,y),s,font=ImageFont.truetype(bold if b else regular,z),fill=color)
txt(28,20,'One OCR transcript, several exact text queries',32,True)
txt(28,62,'Installed 0.41.5 feasibility • identical observed tokens and word geometry',19)
d.rectangle((29,104,52,123),fill='#8995a3');txt(62,100,'Repeated public locate_text',17)
d.rectangle((380,104,403,123),fill='#187e75');txt(413,100,'One transcript + existing projection',17)
txt(835,100,'Median seconds',16)
labels={'gnome':'GNOME dialog','cdc':'CDC poster','fda':'FDA handout','nasa':'NASA factsheet','va':'VA handout','pico':'Pico buttons'}
for i,r in enumerate(rows):
 y=148+i*73;txt(29,y+12,labels[r['id']],20,True)
 x=290;a,b=[statistics.median(z[k]['ms'] for z in r['timings'])/1000 for k in ('repeated','once')]
 for j,(v,c) in enumerate(((a,'#8995a3'),(b,'#187e75'))):
  yy=y+j*27;end=x+round(v*48);d.rounded_rectangle((x,yy,end,yy+23),radius=4,fill=c)
  txt(end+10,yy+1,f'{v:.2f}',16)
txt(29,605,'8 queries on each real page, except Pico (4). Three paired visits; local shared host.',18)
txt(29,635,'Not an OCR accuracy gain. Tiny Pico targeted output is larger than the full descriptor.',17)
im.save(P/'feasibility-proof.png')
