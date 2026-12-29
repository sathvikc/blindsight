from pathlib import Path
import json
from PIL import Image,ImageDraw,ImageFont
import numpy as np
P=Path(__file__).resolve().parent;O=P/'rasters'
rows=json.loads((P/'results.json').read_text())
def lookup(edit,condition):return next(x for x in rows if x['source']=='water' and x['edit']==edit and x['condition']==condition)
f=json.loads((P/'freeze.json').read_text());s=next(x for x in f['sources'] if x['id']=='water');box=s['captures'][0]['target']['box']
def crop(p):
 with Image.open(O/p) as x:return x.convert('RGB').crop(tuple(box))
def arr(p):
 with Image.open(O/p) as x:return np.asarray(x.convert('RGB'))
def panel_mask(row,t):
 d=np.abs(arr(row['first']).astype(np.int16)-arr(row['second']).astype(np.int16)).max(axis=2);m=(d>t);a=np.zeros((*m.shape,3),dtype=np.uint8);a[:]=[238,242,248];a[m]=[217,54,71];return Image.fromarray(a).crop(tuple(box))
fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';boldpath='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
F=lambda n,b=False:ImageFont.truetype(boldpath if b else fontpath,n)
img=Image.new('RGB',(1200,770),'#f6f8fb');d=ImageDraw.Draw(img)
d.text((30,20),'Same-coordinate RGB8: what tolerance does',font=F(32,True),fill='#162033');d.text((30,65),'Actual Water.css input — a controlled text edit and lossy JPEG95 copy',font=F(20),fill='#45536c')
r=lookup('text-edit','jpeg95-mixed');q=lookup('subtle-line','clean')
headers=['Before','Edited JPEG95','Exact pixel mask','Channel tolerance 16']
pics=[crop(r['first']),crop(r['second']),panel_mask(r,0),panel_mask(r,16)]
for i,(h,p) in enumerate(zip(headers,pics)):
 x=30+i*294;d.rounded_rectangle((x,108,x+270,325),radius=13,fill='#fff',outline='#d5dde8',width=2);d.text((x+12,121),h,font=F(16,True),fill='#162033');p=p.resize((250,44),Image.Resampling.NEAREST);img.paste(p,(x+10,156));
 if i==2 or i==3:
  y=r['thresholds'][0 if i==2 else 5];d.text((x+12,218),f"{y['pixels']:,} full-page pixels",font=F(16,True),fill='#162033');d.text((x+12,246),f"{y['on_clean_edit']} on clean edit",font=F(15),fill='#344862');d.text((x+12,271),f"{y['other_pixels']:,} elsewhere",font=F(15),fill='#344862');d.text((x+12,299),'boxes complete' if y['regions_complete'] else 'component cap: no boxes',font=F(13),fill='#9a3a43' if not y['regions_complete'] else '#1b714d')
 else:
  d.text((x+12,218),'Shown: input crop only',font=F(14),fill='#45536c')
d.text((30,350),'There is no safe universal threshold.',font=F(25,True),fill='#162033')
d.text((30,389),'Actual subtle line: same clean source, a deliberately small RGB code change.',font=F(18),fill='#45536c')
for i,t in enumerate((0,1,2,8)):
 x=30+i*294;y=423;p=panel_mask(q,t).resize((250,44),Image.Resampling.NEAREST);d.rounded_rectangle((x,y,x+270,y+170),radius=13,fill='#fff',outline='#d5dde8',width=2);d.text((x+12,y+12),f'Tolerance {t}',font=F(18,True),fill='#162033');img.paste(p,(x+10,y+44));r2=next(z for z in q['thresholds'] if z['threshold']==t);d.text((x+12,y+102),f"{r2['pixels']} full-page pixels",font=F(16,True),fill='#162033');d.text((x+12,y+131),f"{r2['missed_clean_edit']} clean changes hidden",font=F(14),fill='#9a3a43')
d.rounded_rectangle((30,622,1170,704),radius=13,fill='#e4ebf5');d.text((48,634),'Rule: count a pixel if any decoded 8-bit channel differs by more than the caller-selected amount.',font=F(17,True),fill='#162033');d.text((48,666),'Not alignment, perceptual equality, automatic defect detection, or proof of absence.',font=F(17),fill='#45536c')
d.text((30,735),'Source: Kognise Water.css (MIT), controlled local render; crops illustrative, numbers from full 1000×800 images.',font=F(15),fill='#45536c')
img.save(P/'proof.png')
