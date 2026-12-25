"""Recreate frozen public-source controlled color pairs."""
from __future__ import annotations
import argparse,hashlib,json,math,urllib.request
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(root):
 source=root/'source'; dest=root/'cases';source.mkdir(parents=True,exist_ok=True);dest.mkdir(exist_ok=True)
 rows=json.loads((HERE/'sources.json').read_text());cases=[]
 def save(name,a,jpeg=False):
  p=dest/(name+('.jpg' if jpeg else '.png'))
  Image.fromarray(a).save(p,**({'quality':70,'subsampling':2} if jpeg else {}))
  return p
 def pair(name,q,r,m,d,kind,family,source_kind,variant,jpeg=False):
  qp=save(name,q,jpeg)
  with Image.open(r) as im:rs=list(im.size)
  cases.append(dict(id=name,kind=kind,family=family,source_kind=source_kind,variant=variant,query=qp.name,reference=r.name,query_size=[q.shape[1],q.shape[0]],reference_size=rs,query_sha256=sha(qp),reference_sha256=sha(r),truth=None if m is None else np.asarray(m).tolist(),delta=d))
 def shifted(a,d):return np.clip(a.astype(np.int16)+d,0,255).astype(np.uint8)
 def crop(a,i,rotate):
  h,w=a.shape[:2]; angle=math.radians((11 if i%2 else -13) if rotate else 0)
  linear=(1.1 if rotate else 1.31)*np.array([[math.cos(angle),-math.sin(angle)],[math.sin(angle),math.cos(angle)]])
  qw=round(w*.65/1.31);qh=round(h*.65/1.31)
  center=np.array([w*.48,h*.51]); M=np.column_stack((linear,center-linear@[(qw-1)/2,(qh-1)/2]))
  return cv2.warpAffine(a,M,(qw,qh),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP),M
 loaded={}
 for i,row in enumerate(rows):
  path=source/(row['id']+'.img')
  if not path.exists():path.write_bytes(urllib.request.urlopen(row['url'],timeout=60).read())
  with Image.open(path) as im:
   im=im.convert('RGB');im.thumbnail((1000,1000),Image.Resampling.LANCZOS);a=np.asarray(im)
  r=save(row['id']+'-ref',a);loaded[row['id']]=(a,r,row)
  row.update(source_sha256=sha(path),reference=r.name,reference_sha256=sha(r),size=[a.shape[1],a.shape[0]])
  if row['kind']=='temporal-control':continue
  name=row['id']; fam=row['family'];sk=row['kind'];I=np.array([[1,0,0],[0,1,0]])
  b,M=crop(a,i,True);c,N=crop(a,i,False)
  for k,q,m,d,v,j in [('full',a,I,[9,-7,5],'full',False),('rotation',b,M,[-6,8,10],'rotate',False),('jpeg',c,N,[10,10,10],'resampled-jpeg',True)]:
   pair(name+'-'+k,shifted(q,d),r,m,d,'positive',fam,sk,v,j)
  pair(name+'-unchanged',a,r,I,None,'negative',fam,sk,'unchanged')
  pair(name+'-jpeg-control',c,r,N,None,'negative',fam,sk,'jpeg-resampling',True)
  q=a.copy();h,w=a.shape[:2];q[h//3:h//2,w//3:w//2]=[24,153,200]
  pair(name+'-local-object',q,r,I,None,'negative',fam,sk,'local-object')
  q=a.copy();q[:,:w//2]=shifted(q[:,:w//2],[9,-7,5])
  pair(name+'-half-tint',q,r,I,None,'negative',fam,sk,'half-tint')
  q=shifted(a,[9,-7,5]);q[:,:round(w*.08)]=a[:,:round(w*.08)]
  pair(name+'-stripe-untouched',q,r,I,None,'negative',fam,sk,'92%-tinted')
  q=np.clip(np.rint(a.astype(float)*1.10),0,255).astype(np.uint8)
  pair(name+'-gain',q,r,I,None,'negative',fam,sk,'multiplicative-gain')
  q=shifted(a,np.rint(np.linspace(0,16,w))[None,:,None].astype(np.int16))
  pair(name+'-gradient',q,r,I,None,'negative',fam,sk,'gradient')
 for family in ('USGS','NPS','NASA'):
  choices=[v for v in loaded.values() if v[2]['family']==family and v[2]['kind']!='temporal-control']
  a,_,ra=choices[0];_,r,rb=choices[1]
  pair(family.lower()+'-different',a,r,None,None,'negative',family,'genuine-different-source','unrelated')
 if 'florida-aug' in loaded:
  a,_,ra=loaded['florida-sep'];_,r,rb=loaded['florida-aug']
  pair('florida-temporal',a,r,None,None,'challenge','NASA','separate-source-observations','temporal')
 rng=np.random.default_rng(613)
 q=rng.integers(0,256,(180,240,3),np.uint8);reference=np.full((480,640,3),245,np.uint8);reference[15:195,22:262]=q;reference[270:450,362:602]=q
 pair('duplicate',shifted(q,[9,-7,5]),save('duplicates-ref',reference),None,None,'negative','controlled','synthetic','duplicate')
 a=np.full((180,240,3),100,np.uint8);r=save('flat-ref',a)
 pair('flat',shifted(a,[9,-7,5]),r,None,None,'negative','controlled','synthetic','flat')
 return dict(sources=rows,cases=cases,versions={'Pillow':Image.__version__,'opencv':cv2.__version__,'numpy':np.__version__})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--freeze',action='store_true');a=p.parse_args();m=build(a.root)
 f=HERE/'manifest.json'
 if a.freeze:f.write_text(json.dumps(m,indent=2)+'\n')
 elif json.loads(f.read_text())!=m:raise SystemExit('manifest differs')
 print(len(m['sources']),len(m['cases']))
