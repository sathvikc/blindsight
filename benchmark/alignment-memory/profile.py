"""Fresh-process, same-thread-setting stage profile of installed registration."""
from __future__ import annotations
import argparse,hashlib,json,os,resource,sys,time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
import blindsight
from blindsight import image_relation as rel,image_changes as changes
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rss():
 with open('/proc/self/status') as f:
  data={k:int(v.split()[0]) for line in f if ':' in line for k,v in [line.split(':',1)] if k in ('VmRSS','VmHWM')}
 return dict(current_kib=data['VmRSS'],peak_kib=max(data['VmHWM'],resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
def generate(root):
 dst=root/'pairs';dst.mkdir(parents=True,exist_ok=True)
 rows=[]
 rng=np.random.default_rng(522);a=rng.integers(20,230,(1200,1200,3),dtype=np.uint8)
 views={'stress-square':a,'stress-wide':a[:600].copy(),'stress-small':a[:600,:600].copy(),'stress-flat':np.full((1200,1200,3),100,np.uint8)}
 for row in json.loads((HERE.parent/'photometric-offset/manifest.json').read_text())['sources']:
  if row['id'] not in ('grand-bay','denali','hurricane-season'):continue
  p=root/'public'/(row['id']+'.img');assert sha(p)==row['source_sha256']
  with Image.open(p) as im:views[row['id']]=np.asarray(im.convert('RGB'))
 for id,ref in views.items():
  query=np.clip(ref.astype(np.int16)+[9,-7,5],0,255).astype(np.uint8)
  r=dst/(id+'-r.png');q=dst/(id+'-q.png')
  Image.fromarray(ref).save(r);Image.fromarray(query).save(q)
  rows.append({'id':id,'reference':r.name,'query':q.name,'size':[ref.shape[1],ref.shape[0]],'reference_sha256':sha(r),'query_sha256':sha(q)})
 return rows
def run(q,r,operation,instrument):
 steps=[];start=time.perf_counter()
 def stage(label,fn,*args,**kwargs):
  before=rss();t=time.perf_counter();result=fn(*args,**kwargs)
  record={'stage':label,'seconds':time.perf_counter()-t,'before':before,'after':rss()}
  if label=='features':record['descriptors']=0 if result[1] is None else len(result[1])
  steps.append(record);return result
 def wrap(obj,name,label):
  fn=getattr(obj,name)
  setattr(obj,name,lambda *a,**kw:stage(label,fn,*a,**kw))
 if instrument:
  # module-bound default pixel-check function remains original in locate;
  # instrument explicit call via _locate_loaded, but preserve original callback
  # flow and wrap _comparison_pixel_check separately for compare.
  wrap(rel,'_features','features');wrap(rel,'_fit','fit');wrap(rel,'_alternative','alternative')
  wrap(rel,'_load_working_image','decode');wrap(changes,'_load_working_image','decode')
  orig=rel._locate_loaded
  def located(q,r,*,pixel_check=rel._pixel_agreement,method='sift_similarity_pixel_check'):
   return orig(q,r,pixel_check=lambda *a,**kw:stage('pixel_check',pixel_check,*a,**kw),method=method)
  rel._locate_loaded=located;changes._locate_loaded=located
  old_bf=cv2.BFMatcher
  class Matcher:
   def __init__(self,*a,**kw):self.m=old_bf(*a,**kw)
   def knnMatch(self,*a,**kw):return stage('knn_match',self.m.knnMatch,*a,**kw)
   def match(self,*a,**kw):return stage('reverse_match',self.m.match,*a,**kw)
  cv2.BFMatcher=Matcher
  wrap(changes,'_measure','residual')
 if operation=='locate':result=blindsight.locate_image(q,r)
 elif operation=='compare':result=blindsight.compare_images(q,r)
 elif operation.startswith('sift'):
  image=stage('decode',rel._load_working_image,q)
  detector=cv2.SIFT_create(nfeatures=rel._MAX_FEATURES)
  if operation=='sift-detect-only':
   kp=stage('sift_detect',detector.detect,image.gray,None);result={'keypoints':len(kp)}
  else:
   kp,d=stage('sift_detect_compute',detector.detectAndCompute,image.gray,None);result={'keypoints':len(kp),'descriptor_count':len(d) if d is not None else 0}
 else:raise ValueError(operation)
 digest=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
 return {'operation':operation,'instrumented':instrument,'result':result,'digest':digest,'seconds':time.perf_counter()-start,'memory':rss(),'steps':steps,'opencv':cv2.__version__,'threads':cv2.getNumThreads(),'numpy':np.__version__,'pillow':Image.__version__,'package':blindsight.__version__,'loaded_from':Path(blindsight.__file__).parent.name,'cpu_count':os.cpu_count()}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--generate',action='store_true');p.add_argument('--case');p.add_argument('--operation',default='locate');p.add_argument('--instrument',action='store_true');a=p.parse_args()
 if a.generate:print(json.dumps(generate(a.root),indent=2))
 else:
  q=a.root/'pairs'/(a.case+'-q.png');r=a.root/'pairs'/(a.case+'-r.png')
  print(json.dumps(run(q,r,a.operation,a.instrument)))
