"""Annotate actual frozen public table screenshots; no generated example content."""
from pathlib import Path
import json,hashlib
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent
F={};S={}
for loc in (P,P/'supplement'):
 for x in json.loads((loc/'freeze.json').read_text())['sources']:F[x['id']]=(x,loc/'rasters'/x['raster'])
 for x in json.loads((loc/'summary.json').read_text()):S[x['id']]=x
W,H=1460,1100;canvas=Image.new('RGB',(W,H),'#f6f7f8');d=ImageDraw.Draw(canvas)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def f(n,b=False):return ImageFont.truetype(bold if b else font,n)
d.text((38,24),'Existing table geometry: correct examples and misses',font=f(32,True),fill='#1e2228');d.text((38,70),'Actual public table crops. The opt-out removes cell OCR, not geometry errors.',font=f(22),fill='#374151')
for x,c,t in [(38,'#047857','Authored outer bound'),(366,'#b45309','Existing measured bound')]:
 d.line((x,116,x+30,116),fill=c,width=5);d.text((x+40,103),t,font=f(20),fill='#27313c')
plans=[('nlm-1','NLM: fully ruled table','Qualifies - one source family'),('bls-body','BLS: caller-known body crop','Exploratory only - not full table'),('bls-full','BLS: full merged-heading table','Caption included: one fewer band'),('irs-8949-entries','IRS: open entry block','Misses two logical columns')]
for i,(id,title,note) in enumerate(plans):
 x=38+(i%2)*704;y=152+(i//2)*455;box=(x,y,x+680,y+432);d.rounded_rectangle(box,radius=12,fill='white',outline='#b8c0cb',width=2)
 row,p=F[id];m=S[id];assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'];src=Image.open(p).convert('RGB');ow,oh=src.size;scale=min(632/ow,292/oh);nw,nh=round(ow*scale),round(oh*scale);src=src.resize((nw,nh),Image.Resampling.LANCZOS);ox=x+24+(632-nw)//2;oy=y+120+(292-nh)//2
 d.text((x+22,y+14),title,font=f(24,True),fill='#1e2228');truth=m['truth'];observed=m['geometry']['tables'][0];text=f"Authored {truth['rows']}×{truth['cols']}   |   Estimated {observed['rows']}×{observed['cols']}"
 d.text((x+22,y+53),text,font=f(20),fill='#1e2228');success=m.get('qualified',False);d.text((x+22,y+84),note,font=f(19),fill='#047857' if success else '#b42318');canvas.paste(src,(ox,oy));d.rectangle((ox,oy,ox+nw-1,oy+nh-1),outline='#98a2b3')
 def rb(v):return (ox+round(v[0]*nw),oy+round(v[1]*nh),ox+round(v[2]*nw),oy+round(v[3]*nh))
 d.rectangle(rb(truth['box']),outline='#047857',width=3);d.rectangle(rb(observed['bbox']),outline='#b45309',width=2)
d.text((38,1070),'Primary gate failed: NLM variants are correlated. BLS body is a separate known crop. IRS is a blank form.',font=f(17),fill='#374151')
canvas.save(P/'table-proof.png',optimize=True)
