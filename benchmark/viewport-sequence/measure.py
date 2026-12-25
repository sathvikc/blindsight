"""Evaluate frozen truth (not used by candidate)."""
from pathlib import Path
import hashlib,json,time,sys
from collections import defaultdict
import numpy as np
from PIL import Image
import cv2
from blindsight.viewport_overlap import _search
from candidate import measure
root=Path('shots')
freeze=json.loads(Path('freeze.json').read_text())
def read(name,sha):
 p=root/name
 assert hashlib.sha256(p.read_bytes()).hexdigest()==sha, name
 with Image.open(p) as im:return np.asarray(im.convert('RGB'))
def stats(mask,data,reference):
 eq=np.all(data==reference,axis=2)
 return {'claimed':int(mask.sum()),'exact':int((mask&eq).sum()),'wrong':int((mask&~eq).sum())}
def informative(tile):
 g=cv2.cvtColor(tile,cv2.COLOR_RGB2GRAY).astype(np.int16)
 return g.std()>=8 and sum(np.count_nonzero(np.abs(np.diff(g,axis=k))>=16) for k in (0,1))>=12
for c in freeze['cases']:
 frames=[read(n,s) for n,s in zip(c['files'],c['sha256'])]
 start=time.perf_counter();out=measure(frames);duration=time.perf_counter()-start
 rec={'id':c['id'],'kind':c['kind'],'source':c['source'],'category':c['category'],'seconds':duration,'result':out,'offsets_correct':out.get('offsets')==c['expected_offsets'] if c['expected_offsets'] is not None else None}
 if c['expected_offsets'] is not None:
  offsets=c['expected_offsets']; h,w=frames[0].shape[:2]; span=offsets[-1]+h
  full=read(c['reference'],c['reference_sha']); ref=full[c['absolute_y'][0]:c['absolute_y'][0]+span,:w]
  assert ref.shape==(span,w,3),(c['id'],ref.shape)
  rec['span_pixels']=span*w;rec['reference_pixels']=full.shape[0]*full.shape[1]
  opportunity=0
  for y in range(0,span-31,32):
   for x in range(0,w-31,32):
    if sum(d<=y and y+32<=d+h for d in offsets)>=2 and informative(ref[y:y+32,x:x+32]):opportunity+=1024
  rec['informative_opportunity']=opportunity
  def concat(ds):
   raster=np.zeros_like(ref);mask=np.zeros(ref.shape[:2],bool)
   for d,img in zip(ds,frames):
    if d<0 or d+h>span:continue
    region=mask[d:d+h];raster[d:d+h][~region]=img[~region];region[:]=True
   return stats(mask,raster,ref)
  rec['oracle_concat']=concat(offsets)
  pairs=out.get('pairs',[])
  if rec['offsets_correct']:
   rec['measured_concat']=concat(out['offsets'])
   mask=np.zeros(ref.shape[:2],bool);data=np.zeros_like(ref)
   for i,p in enumerate(pairs):
    for s in p.get('sample_tiles',[]):
     x,y,X,Y=s['first'];dy=offsets[i]
     data[y+dy:Y+dy,x:X]=frames[i][y:Y,x:X];mask[y+dy:Y+dy,x:X]=True
   rec['old_samples']=stats(mask,data,ref)
   mask[:]=False;data[:]=0
   for t in out['tiles']:
    x,y,X,Y=t['box'];i=t['sources'][0];dy=offsets[i]
    assert not mask[y:Y,x:X].any()
    for j in t['sources']:
     assert np.array_equal(frames[i][y-dy:Y-dy,x:X],frames[j][y-offsets[j]:Y-offsets[j],x:X])
    data[y:Y,x:X]=frames[i][y-dy:Y-dy,x:X];mask[y:Y,x:X]=True
   rec['candidate']=stats(mask,data,ref)
 print(json.dumps(rec,separators=(',',':')),flush=True)
