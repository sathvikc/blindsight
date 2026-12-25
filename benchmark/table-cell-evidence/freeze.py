"""Create frozen source-coordinate annotations and synthetic fixtures. No detector calls."""
from pathlib import Path
import json, hashlib
from PIL import Image, ImageDraw, ImageFont
import argparse
p=argparse.ArgumentParser();p.add_argument('sources',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=True)
def item(b,t=None,closed=True): return {'box':b,'text':t,'closed':closed}
sources=[
('spreadsheet.png','spreadsheet','https://commons.wikimedia.org/wiki/File:Spreadsheet.png','CC BY-SA 3.0; Stepri2003',None,[
item([38,20,144,40],'Date'),item([144,20,218,40],'Income'),item([218,20,310,40],'Expenses'),item([310,20,377,40],'Profit'),
item([38,40,144,60],'2005-12-17'),item([144,40,218,60],'235 €'),item([218,40,310,60],'128 €'),item([310,40,377,60],'107 €'),
item([38,60,144,80],'2005-12-18'),item([144,60,218,80],'311 €'),item([310,80,377,100],'-9 €'),
item([144,220,218,240],'2.173 €'),item([218,220,310,240],'1.546 €')],False),
('merge.png','visualeditor','https://commons.wikimedia.org/wiki/File:VisualEditor_tables_post-merge_cell.png','CC BY-SA 4.0; WhatamIdoing',None,[
item([16,16,75,45],'Author'),item([75,16,129,45],'World'),item([129,16,231,45],'Source'),item([231,16,418,45],'Description'),
item([75,45,129,119],'Middle Earth'),item([75,119,129,193],'Arda'),item([16,45,75,119],closed=False),item([16,119,75,193],closed=False)],False),
('split.png','visualeditor','https://commons.wikimedia.org/wiki/File:VisualEditor_tables_split_cells.png','CC BY-SA 4.0; WhatamIdoing',None,[
item([16,16,75,45],'Author'),item([75,16,129,45],'World'),item([129,16,231,45],'Source'),item([231,16,418,45],'Description'),
item([75,45,129,119],'Middle Earth'),item([75,119,129,193],'Arda'),item([16,45,75,119],'J. R. R. Tolkien'),item([16,119,75,193],'')],False),
('wip.jpg','wip-accounting','https://commons.wikimedia.org/wiki/File:WIP_Table_Excel_Data.jpg','CC BY-SA 4.0',None,[
item([333,130,404,145],'10,585,000'),item([404,130,475,145],'9,965,000'),item([475,130,540,145],'620,000'),
item([333,145,404,160],'18,986,000'),item([404,145,475,160],'18,136,000'),item([475,145,540,160],'850,000')],False),
('f8949.png','irs','https://www.irs.gov/pub/irs-pdf/f8949.pdf','US federal form; public domain', [76,755,1370,1565],[
item([408,765,527,935],'(b) Date acquired (Mo., day, yr.)'),item([527,765,646,935],'(c) Date sold or disposed of (Mo., day, yr.)'),item([646,765,799,935],'(d) Proceeds (sales price) (see instructions)'),
item([799,765,952,935],'(e) Cost or other basis See the Note below and see Column (e) in the separate instructions.'),
item([952,765,1054,935],closed=False),item([1054,765,1207,935],closed=False),
item([408,935,527,991],''),item([527,935,646,991],''),item([952,935,1054,991],''),item([1054,991,1207,1048],'')],False),
('f4562.png','irs','https://www.irs.gov/pub/irs-pdf/f4562.pdf','US federal form; public domain',[76,1100,1370,1508],[
item([663,1105,782,1161],'(d) Recovery period'),item([782,1105,935,1161],'(e) Convention'),item([935,1105,1139,1161],'(f) Method'),
item([663,1332,782,1360],'25 yrs.'),item([663,1360,782,1389],'50 yrs.'),item([782,1360,935,1389],'MM'),item([935,1360,1139,1389],'S/L'),
item([663,1389,782,1417],'27.5 yrs.'),item([663,1417,782,1445],'27.5 yrs.'),item([782,1417,935,1445],'MM'),item([935,1417,1139,1445],'S/L'),
item([663,1445,782,1473],'39 yrs.')],False),
('dl-2575.jpg','eu-tender','https://huggingface.co/datasets/docling-project/DocLayNet-v1.2','CDLA-Permissive-1.0; test row 2575; revision 0daf93102e2efce76c3e11a274a5e0d0969391d3',None,[
item([586,124,656,348],'Great Lakes'),item([656,124,706,348],'6.00'),item([869,124,909,348],'x'),item([909,124,950,348],'6'),
item([656,348,706,360],'85.00'),item([750,348,795,360],'85.00'),item([656,394,706,426],'3.00'),item([830,394,869,426],'3')],False),
('truth.png','ascii','https://commons.wikimedia.org/wiki/File:BitwiseOr_truth_table.png','CC0',None,[],True),
('cssgrid.png','cssgrid','https://commons.wikimedia.org/wiki/File:CSS_Grid_table_layout.png','CC0',None,[],True),
('dl-2550.jpg','eu-tender-text','https://huggingface.co/datasets/docling-project/DocLayNet-v1.2','CDLA-Permissive-1.0; test row 2550; same revision',None,[],True),
]
rows=[]
for name,family,url,license,crop,truth,negative in sources:
 src=a.sources/name; im=Image.open(src); original_size=list(im.size); sha=hashlib.sha256(src.read_bytes()).hexdigest()
 for cell in truth:
  if crop: cell['box']=[v-crop[i%2] for i,v in enumerate(cell['box'])]
 if crop: im=im.crop(crop)
 # Preserve downloaded bytes for full image cases; explicit lossless crop for forms.
 out=a.output/(name if not crop else name.replace('.png','-crop.png'))
 if crop: im.save(out)
 else: out.write_bytes(src.read_bytes())
 rows.append(dict(file=out.name,family=family,source=url,license=license,source_sha256=sha,source_size=original_size,crop=crop,truth=truth,negative=negative,kind='real',sha256=hashlib.sha256(out.read_bytes()).hexdigest(),size=list(im.size)))
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
for mode in ['closed','merged','broken','crossing','negative']:
 im=Image.new('RGB',(800,520),'white');d=ImageDraw.Draw(im); xs=[50,220,390,560,730];ys=[50,150,250,350,450]
 truth=[]
 if mode!='negative':
  for y in ys: d.line((xs[0],y,xs[-1],y),fill='black',width=3)
  for x in xs:
   if mode=='merged' and x==220:d.line((x,150,x,450),fill='black',width=3)
   elif mode=='broken' and x==220:
    d.line((x,50,x,175),fill='black',width=3);d.line((x,225,x,450),fill='black',width=3)
   else:d.line((x,50,x,450),fill='black',width=3)
  for r in range(4):
   for c in range(4):
    label=f'{(r+1)*100+c+1}'
    closed=not ((mode=='merged' and r==0 or mode=='broken' and r==1) and c in (0,1))
    crossing=mode=='crossing' and r==1 and c in (0,1)
    if not crossing:d.text((xs[c]+40,ys[r]+32),label,fill='black',font=ImageFont.truetype(font,25))
    truth.append(item([xs[c],ys[r],xs[c+1],ys[r+1]],None if crossing or not closed else label,closed))
  # Text overlapping dividing rule: no guarantee that OCR recognizes the full
  # word, but if a native bound crosses it must not be assigned.
  if mode=='crossing':d.text((190,184),'BOUNDARY',fill='black',font=ImageFont.truetype(font,24))
 else:
  for y in ys:d.line((50,y,730,y),fill='black',width=3)
  d.text((85,83),'No vertical cell borders',fill='black',font=ImageFont.truetype(font,25))
 out=a.output/('synthetic-'+mode+'.png');im.save(out);rows.append(dict(file=out.name,family=mode,kind='synthetic',size=list(im.size),sha256=hashlib.sha256(out.read_bytes()).hexdigest(),truth=truth,negative=mode=='negative'))
Path(__file__).with_name('freeze.json').write_text(json.dumps(rows,indent=2)+'\n')
