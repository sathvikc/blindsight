from __future__ import annotations
import argparse,json,hashlib,math,urllib.request
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(root):
 source=root/'source';dst=root/'cases';source.mkdir(parents=True,exist_ok=True);dst.mkdir(exist_ok=True)
 rows=json.loads((HERE/'sources.json').read_text());cases=[];cache={};seen=set()
 def save(id,a,jpeg=False):
  p=dst/(id+('.jpg' if jpeg else '.png'));Image.fromarray(a).save(p,**({'quality':56,'subsampling':2} if jpeg else {}));return p
 def pair(id,q,r,truth,fam,split,kind,variant,jpeg=False):
  p=save(id,q,jpeg);rs=Image.open(r).size
  cases.append(dict(id=id,query=p.name,reference=r.name,query_size=[q.shape[1],q.shape[0]],reference_size=list(rs),query_sha256=sha(p),reference_sha256=sha(r),truth=None if truth is None else np.asarray(truth).tolist(),family=fam,split=split,kind=kind,variant=variant))
 for i,row in enumerate(rows):
  p=source/(row['id']+'.img')
  if not p.exists():p.write_bytes(urllib.request.urlopen(row['url'],timeout=60).read())
  with Image.open(p) as im:
   im=im.convert('RGB');im.thumbnail((1600,1600),Image.Resampling.LANCZOS);a=np.asarray(im)
  fam=row['family'];s='holdout' if fam in seen else 'dev';seen.add(fam)
  row.update(source_sha256=sha(p),split=s,size=[a.shape[1],a.shape[0]])
  id=row['id'];r=save(id+'-reference',a);row.update(reference=r.name,reference_sha256=sha(r));cache[id]=(a,r,row)
  h,w=a.shape[:2]
  for v,angle,scale,fraction in [('crop',0,1.0,.68),('rotation',(-19 if i%2 else 21),1.31,.58),('jpeg',0,1.75,.85),('quarter',90,1.15,.52),('small',(-9 if i%2 else 11),1.28,.29)]:
   rad=math.radians(angle);A=scale*np.array([[math.cos(rad),-math.sin(rad)],[math.sin(rad),math.cos(rad)]])
   W,H=(h,w) if v=='quarter' else (w,h)
   qw=max(72,round(W*fraction/scale));qh=max(64,round(H*fraction/scale));delta=np.array([qw-1,qh-1]);span=np.abs(A)@delta
   A*=min(1.,(w-8)/max(span[0],1),(h-8)/max(span[1],1));half=np.abs(A)@delta/2
   center=half+4+(np.array([w-5,h-5])-2*half-4)*[.43+.08*(i%2),.53-.06*(i%2)]
   M=np.column_stack((A,center-A@(delta/2)));q=cv2.warpAffine(a,M,(qw,qh),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
   pair(id+'-'+v,q,r,M,fam,s,'positive',v,v=='jpeg')
 for fam in sorted(seen):
  for s in ('dev','holdout'):
   cs=[x for x in cache.values() if x[2]['family']==fam and x[2]['split']==s]
   if s=='dev':
    # Distinct development sources from other families only.
    other=next(x for x in cache.values() if x[2]['family']!=fam and x[2]['split']==s)
    cs=cs+[other]
   for j in range(len(cs)-1):
    a,_,ra=cs[j];_,r,rb=cs[j+1]
    pair(fam+'-'+s+'-unrelated-'+str(j),a,r,None,fam,s,'negative','different-original')
 # Deterministic ambiguous duplicate crop and unrelated partial graphic controls.
 for split,seed in [('dev',771),('holdout',921),('holdout',2102)]:
  rng=np.random.default_rng(seed);a=rng.integers(20,240,(220,280,3),np.uint8);r=np.full((720,940,3),245,np.uint8);r[25:245,40:320]=a;r[440:660,590:870]=a
  pair('duplicate-'+str(seed),a,save('duplicate-ref-'+str(seed),r),None,'controlled',split,'negative','duplicate')
  x=rng.integers(0,256,(400,600,3),np.uint8);y=rng.integers(0,256,(400,600,3),np.uint8);x[:155,:195]=y[:155,:195]
  pair('partial-'+str(seed),x,save('partial-ref-'+str(seed),y),None,'controlled',split,'negative','partial-shared')
  x=np.full((320,440,3),180,np.uint8)
  pair('flat-'+str(seed),x,save('flat-ref-'+str(seed),x),None,'controlled',split,'negative','flat')
 return dict(sources=rows,cases=cases,versions={'opencv':cv2.__version__,'numpy':np.__version__,'Pillow':Image.__version__})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--freeze',action='store_true');a=p.parse_args();m=build(a.root);f=HERE/'manifest.json'
 if a.freeze:f.write_text(json.dumps(m,indent=2)+'\n')
 elif json.loads(f.read_text())!=m:raise SystemExit('fixture manifest differs')
 print(len(m['sources']),len(m['cases']))
