from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import json, statistics
p=Path(__file__).resolve().parent
rows=[r for r in json.loads((p/'installed-common-results.json').read_text())['rows'] if r['operation'] in {'single','batch'}]
im=Image.new('RGB',(1280,710),'#f6f8fa');d=ImageDraw.Draw(im)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def f(size,b=False):return ImageFont.truetype(bold if b else font,size)
d.text((46,32),'OCR-only: remove unused image preparation',font=f(32,True),fill='#172b3a')
d.text((48,78),'Actual installed 0.42.0 → 0.42.1 | same dependencies | exact returned JSON',font=f(19),fill='#475569')
d.text((48,128),'Median Python parent peak memory (MiB)',font=f(22,True),fill='#172b3a')
d.rectangle((650,134,670,154),fill='#788da3');d.text((678,130),'0.42.0',font=f(18),fill='#475569')
d.rectangle((850,134,870,154),fill='#22795c');d.text((878,130),'0.42.1',font=f(18),fill='#475569')
ids=list(dict.fromkeys(x['id'] for x in rows));maxram=125
for i,id in enumerate(ids):
 y=180+i*74;r=[x for x in rows if x['id']==id]
 vals=[statistics.median(x['parent_hwm_kib'] for x in r if x['version']==v)/1024 for v in ('0.42.0','0.42.1')]
 d.text((48,y+15),id.replace('-', ' / ').upper(),font=f(18,True),fill='#172b3a')
 for j,(val,color) in enumerate(zip(vals,['#788da3','#22795c'])):
  yy=y+j*30;d.rounded_rectangle((270,yy,270+650*val/maxram,yy+24),radius=4,fill=color);d.text((277+650*val/maxram,yy-1),f'{val:.1f}',font=f(18),fill='#172b3a')
 d.text((1055,y+14),f'−{vals[0]-vals[1]:.1f} MiB',font=f(18,True),fill='#22795c')
d.line((48,634,1232,634),fill='#cbd5e1',width=2)
d.text((48,650),'48 runs. Lower parent peak, not combined system/Tesseract memory. Latency varied; no universal speedup.',font=f(17),fill='#475569')
im.save(p/'installed-proof.png')
