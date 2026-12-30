from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,statistics,sys,gzip
P=Path(__file__).resolve().parent; source=Path(sys.argv[1]) if len(sys.argv)>1 else P/'paired.jsonl'; rows=[json.loads(l) for l in source.read_text().splitlines()] if source.suffix!='.gz' else json.loads(gzip.decompress(source.read_bytes())); old,new=('baseline','direct') if rows[0]['mode'] in ('baseline','direct') else ('old','new')
names=[('bootstrap-standard','Bootstrap 4K · standard'),('bootstrap-primary','Bootstrap 4K · primary'),('bootstrap-primary-6k','Bootstrap 6K · primary'),('datatables-cell-border','DataTables 4K · observed body'),('datatables-cell-border-6k','DataTables 6K · observed body'),('cms-compound-300','CMS PDF · 300 dpi'),('cms-compound-400','CMS PDF · 400 dpi')]
im=Image.new('RGB',(1420,900),'#f8fafc');d=ImageDraw.Draw(im);font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';F=lambda n,b=False:ImageFont.truetype(bold if b else font,n)
d.text((48,36),'Copy only the detected table crop',font=F(40,True),fill='#162238');d.text((50,94),'Same table cells and OCR input. Peak memory of the parent process, MiB.',font=F(24),fill='#354154');d.rectangle((51,146,75,168),fill='#98a2b3');d.text((86,141),'Old: whole RGB copy',font=F(20),fill='#354154');d.rectangle((342,146,366,168),fill='#197b75');d.text((377,141),'New: fresh RGB ROI',font=F(20),fill='#354154');
for i,(id,label) in enumerate(names):
 y=205+i*83; d.text((51,y+12),label,font=F(22,True),fill='#26354b')
 for j,(mode,color) in enumerate(((old,'#98a2b3'),(new,'#197b75'))):
  values=[r['after']['VmHWM']/1024 for r in rows if r['id']==id and r['mode']==mode];m=statistics.median(values);x=520; w=round(m*2.9);d.rounded_rectangle((x,y+j*30,x+w,y+24+j*30),radius=4,fill=color);d.text((x+w+10,y+j*30-2),f'{m:.1f}',font=F(20),fill='#26354b')
d.text((50,810),'Full-grid recognition gate failed: DataTables body omits two header/footer rows; CMS is compound.',font=F(20),fill='#733c20');d.text((50,844),'No new accuracy, global memory, or speed claim. All output pairs identical; actual reader calls retained.',font=F(20),fill='#354154');im.save(P/('installed-proof.png' if old=='old' else 'proof.png'))
