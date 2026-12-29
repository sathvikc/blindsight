"""Derived, credited image proof: only actual Whale Rock sign crop and OCR evidence."""
from pathlib import Path
import json,numpy as np
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent
row=next(x for x in json.loads((P/'supplement-results.json').read_text()) if x['id']=='whale-actual')
case=next(x for x in json.loads((P/'supplement.json').read_text()) if x['id']=='whale-actual')
warp=next(x for x in row['modes'] if x['mode']=='explicit_warp');src=Image.open(P/'whale-actual.png');dst=Image.open(P/'views/whale-actual-explicit_warp.png')
# Crop is for evidence display only, not input used for measured raw OCR.
q=np.asarray(case['quad']);l,t=np.floor(q.min(axis=0)).astype(int)-20;r,b=np.ceil(q.max(axis=0)).astype(int)+20;src=src.crop((int(l),int(t),int(r),int(b)))
dsrc=ImageDraw.Draw(src);ddst=ImageDraw.Draw(dst)
for hit in warp['queries']:
 if not hit['matches']:continue
 for m in hit['matches']:
  for w,points in zip(m['ocr_words'],m['source_quads']):
   p=np.asarray(points)-[l,t];outline=[tuple(z) for z in p];dsrc.line(outline+[outline[0]],fill='#38f2c2',width=7)
   p=np.asarray(w['quad'])*[dst.width,dst.height];outline=[tuple(z) for z in p];ddst.line(outline+[outline[0]],fill='#38f2c2',width=7)
src.thumbnail((510,610));dst.thumbnail((510,610));img=Image.new('RGB',(1100,795),'#f7f8fa');d=ImageDraw.Draw(img)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def txt(x,y,s,z=18,b=False):d.text((x,y),s,font=ImageFont.truetype(bold if b else font,z),fill='#263440')
txt(28,18,'One real oblique sign: rectification helps two labels',29,True);txt(28,61,'Observed literal queries, not automatic page detection or general OCR accuracy.',18)
txt(28,98,'Native crop view: 0/3',22,True);txt(565,98,'Caller-supplied warp: 2/3',22,True)
img.paste(src,(28+(510-src.width)//2,130));img.paste(dst,(565+(510-dst.width)//2,130))
txt(28,745,'Green: mapped word quadrilaterals. Found Trail Description and Protect Yourself; missed Whale Rock.',15)
txt(28,770,'Photo: G. Edward Johnson, CC BY 4.0. Cropped, warped and annotated for measurement; details in README.',14)
img.save(P/'sign-proof.jpg',quality=83,optimize=True)
