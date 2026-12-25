"""Verify exact twin query pixels and measured placement against both known copies."""
from __future__ import annotations
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image
from measure import locate
from blindsight import compare_images
HERE=Path(__file__).resolve().parent
def digest(a):return hashlib.sha256(a.tobytes()).hexdigest()
def run(root):
 rows=[x for x in json.loads((HERE/'manifest.json').read_text())['cases'] if x['variant'] in ('duplicate','duplicate-ui')]
 out=[]
 for row in rows:
  qpath=root/'cases'/row['query'];rpath=root/'cases'/row['reference']
  q=np.asarray(Image.open(qpath).convert('RGB'));r=np.asarray(Image.open(rpath).convert('RGB'))
  assert hashlib.sha256(qpath.read_bytes()).hexdigest()==row['query_sha256']
  assert hashlib.sha256(rpath.read_bytes()).hexdigest()==row['reference_sha256']
  points=[(32,40),(675,430)] if row['variant']=='duplicate-ui' else [(55,38),(585,435)]
  h,w=q.shape[:2];rh,rw=r.shape[:2]
  copies=[]
  for x,y in points:
   region=r[y:y+h,x:x+w];assert np.array_equal(region,q)
   copies.append({'bbox_px':[x,y,x+w,y+h],'sha256_rgb_bytes':digest(region)})
  results=[]
  for cap in (1200,800,600):
   res=locate(qpath,rpath,cap);item={'cap':cap,'result':res}
   if res['status']=='mapped':
    quad=np.asarray(res['reference_quad'])*[rw,rh];err=[]
    for x,y in points:
     exact=np.array([[x,y],[x+w,y],[x+w,y+h],[x,y+h]])
     err.append(float(np.linalg.norm(quad-exact,axis=1).max()))
    item['max_corner_error_px_by_copy']=err
   results.append(item)
  out.append({'id':row['id'],'query_file_sha256':row['query_sha256'],'reference_file_sha256':row['reference_sha256'],'query_rgb_sha256':digest(q),'copies':copies,'results':results,'strict_comparison':compare_images(qpath,rpath)})
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();print(json.dumps(run(a.root),indent=2))
