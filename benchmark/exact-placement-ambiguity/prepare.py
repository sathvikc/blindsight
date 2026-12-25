from __future__ import annotations
import argparse,json,hashlib,urllib.request
from pathlib import Path
import numpy as np,cv2
from PIL import Image,ImageDraw
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(root,prior):
 source=root/'source';dst=root/'cases';source.mkdir(parents=True,exist_ok=True);dst.mkdir(exist_ok=True)
 rows=json.loads((HERE/'sources.json').read_text());cases=[]
 def save(id,a,jpeg=False):
  p=dst/(id+('.jpg' if jpeg else '.png'));Image.fromarray(a).save(p,**({'quality':75,'subsampling':2} if jpeg else {}));return p
 def add(id,q,r,truth,family,kind,scope='native',regression=False,jpeg=False):
  qp=save(id+'-q',q,jpeg);rp=save(id+'-r',r)
  cases.append(dict(id=id,query=qp.name,reference=rp.name,query_size=[q.shape[1],q.shape[0]],reference_size=[r.shape[1],r.shape[0]],query_sha256=sha(qp),reference_sha256=sha(rp),truth=truth,family=family,kind=kind,scope=scope,regression=regression))
 def controls(id,q,fam,i):
  h,w=q.shape[:2];rh,rw=720,1080
  x0,y0=13+17*(i%4),9+13*(i%3);x1,y1=rw-w-20-5*(i%4),rh-h-17-7*(i%3)
  a=np.full((rh,rw,3),245,np.uint8);a[y0:y0+h,x0:x0+w]=q
  b=a.copy();b[y1:y1+h,x1:x1+w]=q
  boxes=[[x0,y0,x0+w,y0+h],[x1,y1,x1+w,y1+h]]
  add(id+'-duplicate',q,b,boxes,fam,'duplicate')
  add(id+'-unique',q,a,boxes[:1],fam,'unique')
  b[y1+h//2,x1+w//2,1]^=1
  add(id+'-near-distractor',q,b,boxes[:1],fam,'unique')
  M=cv2.getRotationMatrix2D((w/2,h/2),9 if i%2 else -11,.95)
  rot=cv2.warpAffine(q,M,(w,h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
  add(id+'-rotated',rot,a,[],fam,'unsupported-transform',scope='native')
  add(id+'-jpeg',q,a,[],fam,'unsupported-transform',scope='native',jpeg=True)
 for i,row in enumerate(rows):
  p=source/(row['id']+'.img')
  if not p.exists():p.write_bytes(urllib.request.urlopen(row['url'],timeout=60).read())
  with Image.open(p) as im:
   im=im.convert('RGB');im.thumbnail((1000,1000),Image.Resampling.LANCZOS);a=np.asarray(im)
  row.update(source_sha256=sha(p),source_size=[a.shape[1],a.shape[0]])
  h,w=a.shape[:2];qw=min(w,330+i%3*12);qh=min(h,220+i%3*8)
  x=(w-qw)//2;y=(h-qh)//2;q=a[y:y+qh,x:x+qw].copy()
  controls(row['id'],q,row['family'],i)
 for i,seed in enumerate((531,876,1043)):
  rng=np.random.default_rng(seed);im=Image.new('RGB',(344,245),'#f3f6f8');d=ImageDraw.Draw(im)
  d.rectangle((0,0,343,39),fill='#18314c');d.text((12,8),'Workspace '+str(seed),fill='white')
  for k in range(9):
   y=48+k*21;d.text((9,y),f'{rng.integers(1000,99999)}  Metric {k}',fill='#243b53');d.rectangle((185,y,185+int(rng.integers(12,142)),y+9),fill='#2684bb')
  q=np.asarray(im);controls('synthetic-panel-'+str(seed),q,'controlled',i)
 for i,seed in enumerate((751,1491)):
  q=np.random.default_rng(seed).integers(0,256,(197,277,3),np.uint8);controls('synthetic-noise-'+str(seed),q,'controlled',i)
 rng=np.random.default_rng(53029);tile=rng.integers(0,256,(40,60,3),np.uint8)
 r=np.tile(tile,(8,8,1));q=r[:160,:180].copy()
 boxes=[[x,y,x+180,y+160] for y in range(0,r.shape[0]-160+1,40) for x in range(0,r.shape[1]-180+1,60)]
 add('periodic-overlap',q,r,boxes,'controlled','duplicate')
 q=np.tile(np.array([[[5,10,15],[210,220,230]]],np.uint8),(64,64,1));q[-1,0]=[75,90,120]
 r=np.tile(np.array([[[5,10,15],[210,220,230]]],np.uint8),(1200,600,1))
 add('anchor-cap',q,r,[],'controlled','cap-control')
 q=np.random.default_rng(3412).integers(0,256,(200,300,3),np.uint8);r=np.full((1300,1500,3),245,np.uint8);r[90:290,55:355]=q;r[1000:1200,1100:1400]=q
 add('resized-duplicate',q,r,[[55,90,355,290],[1100,1000,1400,1200]],'controlled','duplicate','resized')
 m=json.loads((HERE.parent/'compact600-alignment/manifest.json').read_text())
 for row in m['cases']:
  if row['id'] not in ('ui-duplicate-441','ui-duplicate-875'):continue
  qp=prior/'cases'/row['query'];rp=prior/'cases'/row['reference'];assert sha(qp)==row['query_sha256'] and sha(rp)==row['reference_sha256']
  q=np.asarray(Image.open(qp).convert('RGB'));r=np.asarray(Image.open(rp).convert('RGB'))
  add(row['id'],q,r,[[32,40,392,280],[675,430,1035,670]],'prior-regression','duplicate',regression=True)
 return dict(sources=rows,cases=cases,versions={'opencv':cv2.__version__,'numpy':np.__version__,'Pillow':Image.__version__})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('prior',type=Path);p.add_argument('--freeze',action='store_true');a=p.parse_args();m=build(a.root,a.prior);f=HERE/'manifest.json'
 if a.freeze:f.write_text(json.dumps(m,indent=2)+'\n')
 elif json.loads(f.read_text())!=m:raise SystemExit('fixture manifest differs')
 print(len(m['sources']),len(m['cases']))
