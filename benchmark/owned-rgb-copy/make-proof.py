"""Primary matched HWM bars on actual independent public source views; no simulated measurements."""
from pathlib import Path
import json,statistics,hashlib
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent;F=json.loads((P/'freeze.json').read_text());rows=json.loads((P/'results.json').read_text());sources={r['id']:r for r in F['sources']};ids=['arboretum','vondelpark','golden-hours','nist-page'];labels=['Arboretum','iPhone park','Canon 24 MP','NIST PDF, 300 dpi'];
W,H=1500,1010;im=Image.new('RGB',(W,H),'#f5f7fa');d=ImageDraw.Draw(im);font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';f=lambda n,b=False:ImageFont.truetype(bold if b else font,n)
d.text((38,20),'Avoiding an unnecessary decoded RGB copy',font=f(34,True),fill='#1f2937');d.text((38,65),'Fresh-process peak memory (MiB); exact output and same installed dependencies.',font=f(22),fill='#374151');d.rectangle((39,109,66,126),fill='#65758b');d.text((76,102),'0.46 baseline',font=f(20),fill='#334155');d.rectangle((267,109,294,126),fill='#087f8c');d.text((304,102),'Scratch reuse',font=f(20),fill='#334155');d.text((540,104),'Context preparation',font=f(25,True),fill='#1f2937');d.text((1040,104),'Stats / shapes / structure',font=f(25,True),fill='#1f2937')
colors=['#65758b','#087f8c'];scale=1.02
for i,id in enumerate(ids):
 s=sources[id];p=P/s['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==s['sha256'];y=155+i*198;d.rounded_rectangle((35,y,W-35,y+184),radius=10,fill='white',outline='#cbd5e1',width=2)
 with Image.open(p) as src:
  c=src.convert('RGB');
  if id=='nist-page':c=c.crop((int(c.width*.08),int(c.height*.22),int(c.width*.93),int(c.height*.82))) # data area, exclude page header/emblem
  c.thumbnail((236,157),Image.Resampling.LANCZOS);im.paste(c,(48+(236-c.width)//2,y+13+(157-c.height)//2))
 d.text((300,y+25),labels[i],font=f(23,True),fill='#1f2937');d.text((300,y+62),f"{s['size'][0]} × {s['size'][1]}",font=f(21),fill='#4b5563');d.text((300,y+96),'Same output',font=f(20),fill='#087f8c')
 for xi,job in [(538,'context'),(1038,'stats-shapes')]:
  for v,variant in enumerate(('baseline','reuse')):
   q=[r for r in rows if r['plan']['id']==id and r['plan']['job']==job and r['plan']['variant']==variant];assert len(q)==5;med=statistics.median(r['post']['VmHWM']/1024 for r in q);by=y+36+v*67;d.rounded_rectangle((xi,by,xi+round(med*scale),by+36),radius=5,fill=colors[v]);d.text((xi+round(med*scale)+12,by+3),f'{med:.1f}',font=f(24,True),fill='#1f2937')
d.text((35,956),'Five visits per condition; actual source views. Full default peak did not materially change; not a speed or total-memory guarantee.',font=f(20),fill='#374151');im.save(P/'proof.png',optimize=True)
