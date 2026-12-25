"""Separate fresh-process measurement, no threshold or feature changes."""
from __future__ import annotations
import argparse,json,resource,time,subprocess,sys
from pathlib import Path
import numpy as np,cv2
from PIL import Image
from measure import locate,grade
HERE=Path(__file__).resolve().parent
def run(root,case,cap):
 if case.startswith('stress-'):
  p=root/(case+'-q.png');r=root/(case+'-r.png')
  if not p.exists():
   a=np.random.default_rng(522).integers(20,230,(1200,1200,3),np.uint8)
   if case=='stress-wide':a=a[:600]
   Image.fromarray(a).save(r);Image.fromarray(np.clip(a.astype(np.int16)+[9,-7,5],0,255).astype(np.uint8)).save(p)
  row=None
 else:
  row=next(x for x in json.loads((HERE/'manifest.json').read_text())['cases'] if x['id']==case)
  p=root/'cases'/row['query'];r=root/'cases'/row['reference']
 t=time.perf_counter();result=locate(p,r,cap)
 return dict(case=case,cap=cap,seconds=time.perf_counter()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,threads=cv2.getNumThreads(),grade=None if row is None else grade(row,result)[0],result=result)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--case');p.add_argument('--cap',type=int);a=p.parse_args()
 if a.case:print(json.dumps(run(a.root,a.case,a.cap)))
 else:
  out=[]
  for case in ('stress-square','stress-wide','equipment-rotation','yosemite-bear-rotation','pace-rotation','environment-diagram-rotation'):
   # Rotate execution order per repeat; all subprocesses fresh.
   for i in range(3):
    caps=(1200,600,800);caps=caps[i:]+caps[:i]
    for c in caps:out.append(json.loads(subprocess.check_output([sys.executable,__file__,str(a.root),'--case',case,'--cap',str(c)],text=True)))
  print(json.dumps(out))
