"""Exact old vs new public payload parity on previously exposed benchmark pairs."""
from __future__ import annotations
import argparse,hashlib,gzip,json,os,subprocess,sys
from pathlib import Path
from PIL import Image
import numpy as np
HERE=Path(__file__).resolve().parent
def run(history,prior):
 from blindsight import locate_image,compare_images
 plans=[('image_relation','inputs',('locate',)),('aligned_changes','inputs',('compare',)),
        ('photometric-offset','cases',('locate','compare')),('compact-alignment','cases',('locate',)),
        ('compact600-alignment','cases',('locate','compare'))]
 out=[]
 for dataset,folder,ops in plans:
  m=json.loads((HERE.parent/dataset/'manifest.json').read_text());root=prior if dataset=='compact600-alignment' else history/dataset
  for row in m['cases']:
   q=root/folder/row['query'];r=root/folder/row['reference']
   assert hashlib.sha256(q.read_bytes()).hexdigest()==row['query_sha256']
   assert hashlib.sha256(r.read_bytes()).hexdigest()==row['reference_sha256']
   for op in ops:
    payload=(locate_image if op=='locate' else compare_images)(q,r)
    out.append(dict(dataset=dataset,id=row['id'],operation=op,payload=payload))
  print(dataset,len(m['cases']),file=sys.stderr,flush=True)
 return out
def verify(history,prior,old,new):
 assert len(old)==len(new)
 changes=[];digests=[]
 for a,b in zip(old,new):
  assert {k:a[k] for k in ('dataset','id','operation')}=={k:b[k] for k in ('dataset','id','operation')}
  if a['payload']!=b['payload']:
   result=b['payload'] if b['operation']=='locate' else b['payload']['location']
   oldloc=a['payload'] if a['operation']=='locate' else a['payload']['location']
   assert oldloc['status']=='mapped' and result['status']=='abstain' and result['reason']=='exact_duplicate_placement',(a,b)
   dataset=a['dataset'];row=next(x for x in json.loads((HERE.parent/dataset/'manifest.json').read_text())['cases'] if x['id']==a['id'])
   root=prior if dataset=='compact600-alignment' else history/dataset;folder='inputs' if dataset in ('image_relation','aligned_changes') else 'cases'
   q=np.asarray(Image.open(root/folder/row['query']).convert('RGB'));r=np.asarray(Image.open(root/folder/row['reference']).convert('RGB'))
   boxes=result['exact_duplicate_boxes'];assert len(boxes)==2 and boxes[0]!=boxes[1]
   for x0,y0,x1,y1 in boxes:assert np.array_equal(q,r[y0:y1,x0:x1])
   changes.append({'old':a,'new':b})
  digests.append({**{k:a[k] for k in ('dataset','id','operation')},'old_sha256':hashlib.sha256(json.dumps(a['payload'],sort_keys=True).encode()).hexdigest(),'new_sha256':hashlib.sha256(json.dumps(b['payload'],sort_keys=True).encode()).hexdigest()})
 return {'operation_pairs':len(old),'unchanged':len(old)-len(changes),'changes':changes,'digests':digests}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('history',type=Path);p.add_argument('prior',type=Path);p.add_argument('--worker',action='store_true');p.add_argument('--baseline',type=Path);p.add_argument('--candidate',type=Path);a=p.parse_args()
 if a.worker:print(json.dumps(run(a.history,a.prior)))
 else:
  def worker(target):
   return json.loads(subprocess.check_output([sys.executable,__file__,str(a.history.resolve()),str(a.prior.resolve()),'--worker'],cwd=a.history.resolve(),env={**os.environ,'PYTHONPATH':str(target.resolve())},text=True))
  print(json.dumps(verify(a.history,a.prior,worker(a.baseline),worker(a.candidate))))
