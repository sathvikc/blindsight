from pathlib import Path
import argparse, json, hashlib, time
import cv2,numpy as np
from PIL import Image
from blindsight import locate_image
from candidate import search,local_peaks,overlaps,textured

def baselines(q,r,exact=False):
 h,w=q.shape[:2]
 if not textured(q) or h>r.shape[0] or w>r.shape[1]:return {'status':'abstain','matches':[]}
 if exact: score=cv2.matchTemplate(r,q,cv2.TM_CCOEFF_NORMED);threshold=.999
 else:score=cv2.matchTemplate(cv2.cvtColor(r,cv2.COLOR_RGB2GRAY),cv2.cvtColor(q,cv2.COLOR_RGB2GRAY),cv2.TM_CCOEFF_NORMED);threshold=.93
 peaks,n=local_peaks(score,threshold,cap=20000)
 if peaks is None:return {'status':'abstain','matches':[],'proposal_count':n}
 found=[]
 for x,y,s in sorted(peaks,key=lambda v:(-v[2],v[1],v[0])):
  b=[x,y,x+w,y+h]
  if exact and not np.array_equal(q,r[y:y+h,x:x+w]):continue
  if any(overlaps(b,m['box']) for m in found):continue
  found.append({'box':b,'correlation':s})
 return {'status':'matches' if found else 'no_match','matches':found,'proposal_count':n}
def legacy(qpath,rpath):
 d=locate_image(qpath,rpath)
 if d['status']!='mapped':return {'status':'abstain','reason':d['reason'],'matches':[]}
 rw,rh=d['reference_size'];a=np.asarray(d['reference_quad'])*[rw,rh]
 return {'status':'matches','matches':[{'box':[float(a[:,0].min()),float(a[:,1].min()),float(a[:,0].max()),float(a[:,1].max())]}]}
def iou(a,b):
 x=max(0,min(a[2],b[2])-max(a[0],b[0]));y=max(0,min(a[3],b[3])-max(a[1],b[1]))
 inter=x*y;return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)
def grade(m,output):
 truth=m['truth']; boxes=[v['box'] for v in output['matches']]
 pairs=sorted(((iou(a,b),i,j) for i,a in enumerate(truth) for j,b in enumerate(boxes) if all(abs((a[k]+a[k+2]-b[k]-b[k+2])/2)<=3 for k in (0,1))),reverse=True)
 matched=set();used=set()
 for v,i,j in pairs:
  if v<.7:break
  if i not in matched and j not in used:matched.add(i);used.add(j)
 anchor=m['anchor'];anchor_ok=anchor is not None and any(truth[i]==anchor for i in matched)
 return {'true':len(matched),'false':len(boxes)-len(matched),'miss':len(truth)-len(matched),'anchor_true':int(anchor_ok),'nonanchor_true':len(matched)-int(anchor_ok),'nonanchor_truth':len(truth)-int(anchor is not None),'status':output['status'],'reason':output.get('reason'),'expected':m['expect']}
def run(m,root):
 qp=root/m['query'];rp=root/m['reference'];assert hashlib.sha256(qp.read_bytes()).hexdigest()==m['query_sha'];assert hashlib.sha256(rp.read_bytes()).hexdigest()==m['ref_sha']
 q=np.array(Image.open(qp).convert('RGB'));r=np.array(Image.open(rp).convert('RGB'))
 result={'name':m['name'],'category':m['category'],'family':m['family']}
 for method,fn in [('legacy',lambda:legacy(qp,rp)),('naive',lambda:baselines(q,r)),('exact',lambda:baselines(q,r,True)),('candidate',lambda:search(q,r))]:
  t=time.monotonic();o=fn();o['seconds']=time.monotonic()-t;result[method]={'output':o,'grade':grade(m,o)}
 return result
def summary(rows):
 for kind in ('real','synthetic'):
  selected=[r for r in rows if (r['category']=='synthetic')==(kind=='synthetic')]
  print(kind)
  for method in ('legacy','naive','exact','candidate'):
   data=[r[method]['grade'] for r in selected]
   print(method,{k:sum(x[k] for x in data) for k in ('true','false','miss','anchor_true','nonanchor_true','nonanchor_truth')},'median',np.median([r[method]['output']['seconds'] for r in selected]),'max',max(r[method]['output']['seconds'] for r in selected))
  if kind=='real':
   for f in sorted({r['family'] for r in selected}):
    rr=[r for r in selected if r['family']==f]
    print(f,{m: [sum(r[m]['grade'][k] for r in rr) for k in ('nonanchor_true','nonanchor_truth','false')] for m in ('legacy','naive','exact','candidate')})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('fixtures',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
 with a.out.open('w') as f:
  for m in json.loads(Path(__file__).with_name('freeze.json').read_text()):
   r=run(m,a.fixtures);f.write(json.dumps(r)+'\n');f.flush();print(r['name'],{k:r[k]['grade'] for k in ('legacy','naive','exact','candidate')},flush=True)
 summary([json.loads(l) for l in a.out.read_text().splitlines()])
