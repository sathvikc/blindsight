"""Fresh-process baseline/candidate memory and time, alternating order."""
from __future__ import annotations
import argparse,json,os,resource,subprocess,sys,time
from pathlib import Path
import numpy as np,cv2
from PIL import Image
HERE=Path(__file__).resolve().parent
def fixtures(root):
 rng=np.random.default_rng(522);a=rng.integers(20,230,(1200,1200,3),np.uint8)
 pairs={}
 for id,ref in [('stress-square',a),('stress-wide',a[:600])]:
  q=np.clip(ref.astype(np.int16)+[9,-7,5],0,255).astype(np.uint8)
  p=root/(id+'-q.png');r=root/(id+'-r.png');Image.fromarray(q).save(p);Image.fromarray(ref).save(r);pairs[id]=(p,r)
 q=a[300:850,240:940];p=root/'stress-native-crop-q.png';r=root/'stress-native-crop-r.png';Image.fromarray(q).save(p);Image.fromarray(a).save(r);pairs['stress-native-crop']=(p,r)
 m=json.loads((HERE/'manifest.json').read_text())
 for id in ('yellowstone-unique','synthetic-panel-1043-duplicate','anchor-cap','periodic-overlap'):
  row=next(x for x in m['cases'] if x['id']==id);pairs[id]=(root/'cases'/row['query'],root/'cases'/row['reference'])
 return pairs
def worker(q,r,operation):
 from blindsight import locate_image,compare_images,__version__
 t=time.perf_counter();res=(locate_image if operation=='locate' else compare_images)(q,r)
 return {'seconds':time.perf_counter()-t,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'threads':cv2.getNumThreads(),'version':__version__,'status':res['status']}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--baseline',type=Path);p.add_argument('--candidate',type=Path);p.add_argument('--worker',nargs=3);a=p.parse_args()
 if a.worker:print(json.dumps(worker(*a.worker)))
 else:
  root=a.root.resolve();pairs=fixtures(root);out=[]
  for id,(q,r) in pairs.items():
   for operation in ('locate','compare'):
    for repeat in range(5):
     order=[('base',a.baseline),('candidate',a.candidate)]
     if repeat%2:order.reverse()
     for label,target in order:
      res=json.loads(subprocess.check_output([sys.executable,__file__,str(root),'--worker',str(q),str(r),operation],cwd=root,env={**os.environ,'PYTHONPATH':str(target.resolve())},text=True))
      res.update(case=id,operation=operation,repeat=repeat,label=label);out.append(res)
  print(json.dumps(out))
