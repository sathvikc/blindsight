"""Public operation payloads and independent exact RGB translation oracle."""
from __future__ import annotations
import argparse,json,hashlib,time
from pathlib import Path
import numpy as np
from PIL import Image
from blindsight import locate_image,compare_images
HERE=Path(__file__).resolve().parent
def oracle(q,r,kind):
 # Independent necessary anchor: rarest of 32 deterministic sampled RGB
 # positions by exact mask count (not candidate full-row method).
 h,w=q.shape[:2];rh,rw=r.shape[:2]
 if h>rh or w>rw:return []
 if kind=='cap-control':
  # Known unique final pixel color doesn't occur anywhere in reference.
  assert not np.any(np.all(r==q[-1,0],axis=2))
  return []
 # Pick rarest among exact sampled anchor masks. Verify every proposed pair.
 positions=[(int(y),int(x)) for y in np.linspace(0,h-1,min(5,h),dtype=int) for x in np.linspace(0,w-1,min(7,w),dtype=int)]
 best=None
 for y,x in positions:
  view=r[y:y+rh-h+1,x:x+rw-w+1];mask=np.all(view==q[y,x],axis=2)
  n=int(mask.sum())
  if best is None or n<best[0]:best=n,mask
  if n==0:return []
 ys,xs=np.nonzero(best[1]);out=[]
 for y,x in zip(ys,xs):
  x,y=int(x),int(y)
  if np.array_equal(q,r[y:y+h,x:x+w]):out.append([x,y,x+w,y+h])
 return out
def run(root,with_private=False):
 m=json.loads((HERE/'manifest.json').read_text());out=[]
 for row in m['cases']:
  qp=root/'cases'/row['query'];rp=root/'cases'/row['reference']
  assert hashlib.sha256(qp.read_bytes()).hexdigest()==row['query_sha256']
  assert hashlib.sha256(rp.read_bytes()).hexdigest()==row['reference_sha256']
  q=np.asarray(Image.open(qp).convert('RGB'));r=np.asarray(Image.open(rp).convert('RGB'))
  actual=oracle(q,r,row['kind']);assert sorted(actual)==sorted(row['truth']),(row['id'],actual,row['truth'])
  loc=locate_image(qp,rp);comp=compare_images(qp,rp)
  receipt=dict(id=row['id'],family=row['family'],kind=row['kind'],scope=row['scope'],regression=row['regression'],oracle=actual,locate=loc,compare=comp)
  if with_private:
   from blindsight.image_relation import _exact_translation_duplicates
   if row['scope']=='native':
    receipt['probe']=_exact_translation_duplicates(q,r)
  out.append(receipt)
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--private',action='store_true');a=p.parse_args();print(json.dumps(run(a.root,a.private)))
