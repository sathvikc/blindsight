"""Earlier diagnostic comparators and unchanged single-image defaults."""
from __future__ import annotations
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
from PIL import Image
import numpy as np
HERE=Path(__file__).resolve().parent
REPO=HERE.parent.parent
def run(history):
 from blindsight import locate_image,compare_images,extract,find_occurrences,measure_viewport_overlap
 out={}
 m=json.loads((HERE.parent/'local-occurrences/freeze.json').read_text());root=history/'local-occurrences/cases'
 for row in m:
  q=root/row['query'];r=root/row['reference']
  assert hashlib.sha256(q.read_bytes()).hexdigest()==row['query_sha']
  assert hashlib.sha256(r.read_bytes()).hexdigest()==row['ref_sha']
  out['local-occurrences:'+row['name']]=locate_image(q,r)
 m=json.loads((HERE.parent/'alignment-memory/manifest.json').read_text());root=history/'alignment-memory/pairs'
 for row in m:
  q=root/row['query'];r=root/row['reference']
  assert hashlib.sha256(q.read_bytes()).hexdigest()==row['query_sha256']
  assert hashlib.sha256(r.read_bytes()).hexdigest()==row['reference_sha256']
  out['memory:'+row['id']+':locate']=locate_image(q,r)
  out['memory:'+row['id']+':compare']=compare_images(q,r)
 source=REPO/'examples/scoped-diagram/whole.png';cut=REPO/'examples/scoped-diagram/cut.png';patch=history/'patch.png'
 with Image.open(source) as im:im.crop((64,64,144,144)).save(patch)
 out['example:locate']=locate_image(patch,source);out['example:compare']=compare_images(cut,source)
 out['example:occurrences']=find_occurrences(patch,source)
 out['example:overlap']=measure_viewport_overlap(REPO/'examples/viewport-overlap/first.png',REPO/'examples/viewport-overlap/second.png')
 for name in ('receipt.png','app_ui.png','qr_code.png','bar_chart.png'):
  p=REPO/'examples/images'/name;d=extract(str(p));out['default:'+name]={'json':d.to_json(),'text':d.to_text()}
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('history',type=Path);p.add_argument('--worker',action='store_true');p.add_argument('--baseline',type=Path);p.add_argument('--candidate',type=Path);a=p.parse_args()
 if a.worker:print(json.dumps(run(a.history)))
 else:
  def worker(target):
   return json.loads(subprocess.check_output([sys.executable,__file__,str(a.history.resolve()),'--worker'],cwd=a.history.resolve(),env={**os.environ,'PYTHONPATH':str(target.resolve())},text=True))
  x,y=worker(a.baseline),worker(a.candidate);assert x.keys()==y.keys()
  changes=[k for k in x if x[k]!=y[k]]
  assert not changes, changes
  print(json.dumps({'checks':len(x),'unchanged':len(x),'digests':{k:hashlib.sha256(json.dumps(v,sort_keys=True).encode()).hexdigest() for k,v in x.items()}},indent=2))
