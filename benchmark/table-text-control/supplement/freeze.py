"""Exploratory authored PDF geometry, no BlindSight or OCR dependencies."""
from pathlib import Path
import fitz,hashlib,json,math
P=Path(__file__).resolve().parent;(P/'rasters').mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
sources=[]
# Example #3 vector rules on PDF p10, not real census data. Explicit body ROI is
# separate from its full merged-heading region; corresponding vector fill rects
# are recorded to check row/column boundaries independently of raster methods.
# IRS source is an empty public form; entry widgets (11 row groups x 8 fields),
# not a closed complete visual grid. No populated return or other personal data.
plans=[('bls-full','BLS','merged/ragged','bls-table.pdf',9,(196.5,486.5,415.5,630.2),6,4,'https://www.bls.gov/osmr/research-papers/2004/pdf/st040250.pdf'),('bls-body','BLS','separated','bls-table.pdf',9,(196.5,558.19,415.5,630.2),3,4,'https://www.bls.gov/osmr/research-papers/2004/pdf/st040250.pdf'),('irs-8949-entries','IRS','open/incomplete','f8949.pdf',0,(35.75,396,576.25,660.01),11,8,'https://www.irs.gov/pub/irs-pdf/f8949.pdf')]
for id,family,category,filename,page,box,rows,cols,url in plans:
 doc=fitz.open(P/filename);p=doc[page];scale=2
 # Native rendered pixel bounds explicit, margin 3 PDF points; no resize.
 clip=fitz.Rect(box[0]-3,box[1]-3,box[2]+3,box[3]+3);pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),clip=clip,alpha=False,annots=True);raster=id+'.png';pix.save(P/'rasters'/raster)
 r=[box[0]*scale-pix.x,box[1]*scale-pix.y,box[2]*scale-pix.x,box[3]*scale-pix.y]
 relevant=[]
 for d in p.get_drawings():
  q=d['rect'];
  if q.intersects(clip) and (q.width>20 or q.height>10):relevant.append([round(x,4) for x in q])
 widgets=[]
 if family=='IRS':
  for w in p.widgets():
   if 'Table_Line1_Part1' in w.field_name:widgets.append({'row':w.field_name.split('.Row')[1].split(']')[0]+']','box':list(w.rect)})
  assert len(widgets)==88, len(widgets)
 sources.append(dict(id=id,family=family,category=category,source=url,source_file=filename,source_sha256=sha(P/filename),page_zero_index=page,scale=scale,raster=raster,sha256=sha(P/'rasters'/raster),size=[pix.width,pix.height],clip_points=list(clip),pixmap_origin=[pix.x,pix.y],oracle=dict(rows=rows,cols=cols,grid_box=r,vector_outer_box=box,vector_rule_rectangles=relevant,widgets=widgets)))
freeze={'protocol':'Exploratory supplemental after primary frozen gate failed. Fixed PDF p10 example3 and its explicit 3-row body ROI, official blank IRS form entry block, no pooling or replacement. Same 1 detection/exact rows+cols/IoU>=.9 criterion for separated/ruled only; complex/open separately. No hidden semantic claim.','renderer':fitz.__doc__.strip(),'sources':sources}
(P/'freeze.json').write_text(json.dumps(freeze,indent=2)+'\n'); print(sha(P/'freeze.json'),[(x['id'],x['size'],x['sha256']) for x in sources]);
