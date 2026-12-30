import json,time
import numpy as np
from pathlib import Path
from PIL import Image
from blindsight import measure_viewport_overlap,compare_pixel_changes
plans=json.load(open('freeze.json'));out=[];cache={};Path('crops').mkdir(exist_ok=True)
for p in plans:
 a,b=p['a'],p['b'];k=(a,b)
 if k not in cache:
  start=time.perf_counter();o=measure_viewport_overlap(a,b);tm=time.perf_counter()-start
  naive=compare_pixel_changes(a,b);cache[k]=(o,tm,naive)
 o,tm,naive=cache[k]
 row=dict(id=p['id'],offset=p['offset'],overlap=o,overlap_s=tm,naive_status=naive['status'],naive_changed=naive.get('changed_pixels'))
 if p['boxes']:
  start=time.perf_counter()
  vals=[np.asarray(Image.open(f).crop(box)) for f,box in zip((a,b),p['boxes'])]
  direct=int(np.any(vals[0]!=vals[1],axis=2).sum())
  ds=time.perf_counter()-start;start=time.perf_counter()
  dest=[]
  for i,v in enumerate(vals):
   f=f"crops/{p['id']}-{i}.png";Image.fromarray(v).save(f);dest.append(f)
  r=compare_pixel_changes(*dest);cs=time.perf_counter()-start
  assert r['changed_pixels']==direct,(p['id'],r,direct)
  # Every component bbox must map inside both original coordinate boxes.
  mapped=[]
  for region in r['regions']:
   x0,y0,x1,y1=region['box_pixels']
   assert 0<=x0<x1<=vals[0].shape[1] and 0<=y0<y1<=vals[0].shape[0]
   mapped.append([[x0+box[0],y0+box[1],x1+box[0],y1+box[1]] for box in p['boxes']])
  row.update(direct_changed=direct,direct_seconds=ds,export_compare_seconds=cs,measured=r,mapped_boxes=mapped)
 out.append(row)
 print(p['id'],o['status'],o.get('offset'),o.get('reason'),'naive',row['naive_changed'],'crop',row.get('direct_changed'),flush=True)
Path('results.json').write_text(json.dumps(out,indent=2)+'\n')
