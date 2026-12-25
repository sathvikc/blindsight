"""Run in a fresh process; candidate only, no comparison baselines."""
from __future__ import annotations
import argparse,json,resource,time,subprocess,sys
from pathlib import Path
import numpy as np
from PIL import Image
from measure import observations,statistic,witness,_load_working_image,_locate_loaded,_working_matrix
def run(root):
 q=_load_working_image(root/'stress-query.png')
 r=_load_working_image(root/'stress-reference.png')
 t=time.perf_counter();loc=_locate_loaded(q,r);alignment=time.perf_counter()-t
 align_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 if loc['status']!='mapped':raise RuntimeError(loc)
 t=time.perf_counter();a,b,v=observations(q.rgb,r.rgb,_working_matrix(loc,q.gray.shape,r.gray.shape));base,s=statistic(a,b,v);cand=witness(base,s,v)
 return {'candidate':cand,'alignment_seconds':alignment,'measurement_seconds':time.perf_counter()-t,'peak_rss_kib_after_alignment':align_rss,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--measure',action='store_true');a=p.parse_args()
 if a.measure:print(json.dumps(run(a.root)))
 else:
  a.root.mkdir(exist_ok=True,parents=True)
  rng=np.random.default_rng(522);array=rng.integers(20,230,(1200,1200,3),dtype=np.uint8)
  Image.fromarray(array).save(a.root/'stress-reference.png')
  Image.fromarray(np.clip(array.astype(np.int16)+[9,-7,5],0,255).astype(np.uint8)).save(a.root/'stress-query.png')
  subprocess.run([sys.executable,__file__,str(a.root),'--measure'],check=True)
