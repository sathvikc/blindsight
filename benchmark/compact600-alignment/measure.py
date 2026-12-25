"""Experimental cap only; existing strict alignment unchanged."""
from __future__ import annotations
import argparse,json,resource,time,math,subprocess,sys
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
from blindsight.context import load_context
from blindsight.image_relation import _locate_loaded
HERE=Path(__file__).resolve().parent
def load(path,cap):
 ctx=load_context(str(path),max_side=cap);ctx.pil.close();return ctx
def locate(q,r,cap):
 return _locate_loaded(load(q,cap),load(r,cap))
def grade(row,result):
 if result['status']!='mapped':return ('miss' if row['kind']=='positive' else 'abstained'),None
 if row['kind']=='negative':return 'false',None
 w,h=row['query_size'];rw,rh=row['reference_size'];p=np.array([[0.,0],[w-1.,0],[w-1.,h-1.],[0,h-1.]])
 norm=np.asarray(result['query_to_reference']);m=np.asarray(row['truth'])
 actual=((p+.5)/[w,h]@norm[:,:2].T+norm[:,2])*[rw,rh]-.5
 expected=p@m[:,:2].T+m[:,2];error=float(np.linalg.norm(actual-expected,axis=1).max())
 return ('correct' if error<=max(4.,.005*max(rw,rh)) else 'wrong'),error
def run(root,split,caps):
 rows=json.loads((HERE/'manifest.json').read_text())['cases'];out=[]
 for row in rows:
  if row['split']!=split:continue
  for c in caps:
   t=time.perf_counter();result=locate(root/'cases'/row['query'],root/'cases'/row['reference'],c);elapsed=time.perf_counter()-t
   g,e=grade(row,result);out.append(dict(id=row['id'],family=row['family'],kind=row['kind'],variant=row['variant'],cap=c,grade=g,corner_error=e,result=result,seconds=elapsed))
 return out
def stress(root,c):
 paths=[root/'stress-q.png',root/'stress-r.png']
 if not paths[0].exists():
  a=np.random.default_rng(522).integers(20,230,(1200,1200,3),np.uint8)
  Image.fromarray(a).save(paths[1]);Image.fromarray(np.clip(a.astype(np.int16)+[9,-7,5],0,255).astype(np.uint8)).save(paths[0])
 t=time.perf_counter();res=locate(*paths,c);return dict(cap=c,seconds=time.perf_counter()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,threads=cv2.getNumThreads(),result=res)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--split',choices=('dev','holdout'));p.add_argument('--caps',type=int,nargs='+');p.add_argument('--stress',type=int);a=p.parse_args()
 if a.stress:print(json.dumps(stress(a.root,a.stress)))
 else:print(json.dumps(run(a.root,a.split,a.caps)))
