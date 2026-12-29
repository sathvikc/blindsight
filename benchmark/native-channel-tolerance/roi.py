"""Separate predeclared supplemental exact target-box comparator and max-threshold crop."""
from pathlib import Path
import json,hashlib
import numpy as np
from PIL import Image
import blindsight
P=Path(__file__).resolve().parent;O=P/'rasters';F=json.loads((P/'freeze.json').read_text());E=json.loads((P/'encoded-freeze.json').read_text())
def arr(p):
 with Image.open(p) as x:return np.asarray(x.convert('RGB'))
def delta(a,b):return np.abs(a.astype(np.int16)-b.astype(np.int16)).max(axis=2)
rows=[]
for s in F['sources']:
 captures={x['mode']:x for x in s['captures']};id=s['id']
 x0,y0,x1,y1=captures['base']['target']['box'];crop=[x0/1000,y0/800,x1/1000,y1/800]
 A=arr(O/captures['base']['raster'])
 for m in ('text-edit','accent-line','subtle-line','strong-fill'):
  oracle=delta(A,arr(O/captures[m]['raster']))>0
  plans=[('clean',O/captures['base']['raster'],O/captures[m]['raster'])]
  files={(x['original'],x['codec']):O/x['file'] for x in E['outputs'] if x['source']==id}
  for c in F['codec_modes']:
   k=c['type'].lower()+str(c['quality']);plans.extend([(k+'-mixed',O/captures['base']['raster'],files[m,k]),(k+'-both',files['base',k],files[m,k])])
  for tag,a,b in plans:
   d=delta(arr(a),arr(b));actual=blindsight.compare_pixel_changes(a,b,crop=crop);assert actual['region']['box_pixels']==[x0,y0,x1,y1]
   o=oracle[y0:y1,x0:x1];d=d[y0:y1,x0:x1];assert actual['changed_pixels']==int((d>0).sum())
   rows.append(dict(source=id,edit=m,condition=tag,crop=[x0,y0,x1,y1],oracle_full=int(oracle.sum()),oracle_crop=int(o.sum()),exact_crop=actual,thresholds=[{'threshold':t,'count':int((d>t).sum()),'on_clean_edit':int(((d>t)&o).sum()),'other_pixels':int(((d>t)&~o).sum()),'missed_clean_edit':int(((d<=t)&o).sum())} for t in F['thresholds']]))
(P/'roi-results.json').write_text(json.dumps(rows,separators=(',',':'))+'\n');print('ROI',len(rows))
