import argparse,json,hashlib,time,math
from pathlib import Path
import numpy as np
from PIL import Image
from blindsight import find_occurrences,locate_image
from candidate import search,iou,quad
def previous(q,r):
 result=find_occurrences(q,r)
 return dict(status=result['status'],reason=result.get('reason'),matches=[dict(box=m['box_pixels'],rotation=0,quad=quad(m['box_pixels'],0)) for m in result['matches']])
def strict(q,r):
 d=locate_image(q,r)
 if d['status']!='mapped':return dict(status='abstain',reason=d['reason'],matches=[])
 corners=np.asarray(d['reference_quad'])*d['reference_size'];b=[float(corners[:,0].min()),float(corners[:,1].min()),float(corners[:,0].max()),float(corners[:,1].max())]
 # Grade actual corresponding corners, not an independently guessed rotation.
 a=min((0,90,180,270),key=lambda angle:float(np.linalg.norm(corners-np.asarray(quad(b,angle)),axis=1).max()))
 return dict(status='matches',matches=[dict(box=b,rotation=a,quad=corners.tolist())])
def grade(m,out):
 truth=m['truth'];boxes=out['matches'];pairs=[]
 for i,t in enumerate(truth):
  q=np.asarray(quad(t['box'],t['rotation']));lim=max(4,.08*min(t['box'][2]-t['box'][0],t['box'][3]-t['box'][1]))
  for j,p in enumerate(boxes):
   corner=float(np.linalg.norm(q-np.asarray(p['quad']),axis=1).max());overlap=iou(t['box'],p['box'])
   if p['rotation']==t['rotation'] and overlap>=.70 and corner<=lim:pairs.append((overlap,-corner,i,j))
 seen=set();used=set();errors=[]
 for _,neg,i,j in sorted(pairs,reverse=True):
  if i in seen or j in used:continue
  seen.add(i);used.add(j);b=truth[i]['box'];short=min(b[2]-b[0],b[3]-b[1])
  errors.append(dict(truth=i,prediction=j,max_corner_px=-neg,max_corner_relative=-neg/short))
 return dict(true=len(seen),false=len(boxes)-len(used),miss=len(truth)-len(seen),transformed_true=sum(truth[i]['transformed'] for i in seen),transformed_truth=sum(t['transformed'] for t in truth),anchor_true=sum(truth[i]['anchor'] for i in seen),status=out['status'],reason=out.get('reason'),expect=m['expect'],errors=errors)
def run(m,root):
 qp=root/m['query'];rp=root/m['reference'];assert hashlib.sha256(qp.read_bytes()).hexdigest()==m['query_sha'];assert hashlib.sha256(rp.read_bytes()).hexdigest()==m['reference_sha']
 q=np.asarray(Image.open(qp).convert('RGB'));r=np.asarray(Image.open(rp).convert('RGB'));res={k:m[k] for k in ['name','family','category']}
 for name,fn in [('same',lambda:previous(qp,rp)),('strict',lambda:strict(qp,rp)),('naive',lambda:search(q,r,True)),('candidate',lambda:search(q,r))]:
  start=time.monotonic();out=fn();out['seconds']=time.monotonic()-start
  res[name]={'grade':grade(m,out),'output':out}
 return res
def summary(rows):
 for kind in ['real','controlled']:
  print(kind)
  sel=[r for r in rows if (r['category']=='controlled')==(kind=='controlled')]
  for method in ('same','strict','naive','candidate'):
   gs=[r[method]['grade'] for r in sel];times=[r[method]['output']['seconds'] for r in sel]
   errs=[e['max_corner_px'] for g in gs for e in g['errors']]
   print(method,{k:sum(g[k] for g in gs) for k in ('true','false','miss','transformed_true','transformed_truth','anchor_true')},'median,max seconds',np.median(times),max(times),'corner median,max',(np.median(errs),max(errs)) if errs else None)
  for fam in sorted({r['family'] for r in sel}):
   rr=[r for r in sel if r['family']==fam]
   print(fam,{k:[sum(r[k]['grade'][m] for r in rr) for m in ('transformed_true','transformed_truth','false')] for k in ('same','strict','naive','candidate')})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('fixtures',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
 with a.out.open('w') as f:
  for m in json.loads(Path(__file__).with_name('freeze.json').read_text()):
   out=run(m,a.fixtures);f.write(json.dumps(out)+'\n');f.flush()
   print(m['name'],{k:{j:v for j,v in out[k]['grade'].items() if j!='errors'} | {'seconds':round(out[k]['output']['seconds'],3)} for k in ('same','strict','naive','candidate')},flush=True)
 summary([json.loads(l) for l in a.out.read_text().splitlines()])
