import argparse,json,hashlib,time
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from blindsight import locate_image
from candidate import search,overlap,min_overlap,identity,abstain

def answer(h,w,d,**kw):
 if not d or h-abs(d)<min_overlap(h):return abstain('no_supported_moving_offset',**kw)
 a,b=overlap(h,w,d);return dict(status='aligned',offset=d,first_overlap=a,second_overlap=b,**kw)

def phase(a,b):
 h,w=a.shape[:2]
 if a.shape!=b.shape:return abstain('different_dimensions')
 if np.array_equal(a,b):return identity()
 ga=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY).astype(np.float32);gb=cv2.cvtColor(b,cv2.COLOR_RGB2GRAY).astype(np.float32)
 (dx,dy),response=cv2.phaseCorrelate(ga,gb)
 if not np.isfinite([dx,dy,response]).all() or abs(dx)>2 or response<.20:return abstain('phase_unsupported',response=float(response))
 return answer(h,w,round(-dy),response=float(response),estimated_dx=float(dx),estimated_dy=float(dy))

def central(a,b):
 h,w=a.shape[:2]
 if a.shape!=b.shape:return abstain('different_dimensions')
 if np.array_equal(a,b):return identity()
 g=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY);t=cv2.cvtColor(b,cv2.COLOR_RGB2GRAY);pw=min(160,w);x=(w-pw)//2;y=(h-48)//2
 template=t[y:y+48,x:x+pw]
 if template.std()<6:return abstain('low_texture')
 score=cv2.matchTemplate(g[:,x:x+pw],template,cv2.TM_CCOEFF_NORMED).ravel()
 k=int(np.argmax(score));s=float(score[k])
 if s<.97:return abstain('no_center_match',correlation=s)
 return answer(h,w,k-y,correlation=s)

def old(ap,bp,a,b):
 if a.shape!=b.shape:return abstain('different_dimensions')
 if np.array_equal(a,b):return identity()
 d=locate_image(bp,ap)
 if d['status']!='mapped':return abstain(d['reason'])
 h,w=a.shape[:2]
 q=np.asarray(d['reference_quad'])*[w,h];orig=np.asarray([[0,0],[w,0],[w,h],[0,h]])
 diff=q-orig;med=np.median(diff,axis=0)
 if abs(med[0])>2 or np.max(np.linalg.norm(diff-med,axis=1))>2:return abstain('not_vertical_translation')
 return answer(h,w,round(float(med[1])))

def grade(m,r):
 positive=m['kind'] in ('real_positive','controlled_positive')
 if not positive:return dict(correct=r['status']!='aligned',false=r['status']=='aligned',miss=False,edge_error=None,offset_error=None)
 if r['status']!='aligned':return dict(correct=False,false=False,miss=True,edge_error=None,offset_error=None)
 t=m['truth'];off=abs(r['offset']-t['delta']);edge=max(abs(x-y) for k,j in [('first_overlap','first'),('second_overlap','second')] for x,y in zip(r[k],t[j]))
 ok=off<=1 and edge<=1;return dict(correct=ok,false=not ok,miss=not ok,edge_error=edge,offset_error=off)

def run(m,root):
 ap=root/m['first'];bp=root/m['second']
 assert hashlib.sha256(ap.read_bytes()).hexdigest()==m['first_sha']
 assert hashlib.sha256(bp.read_bytes()).hexdigest()==m['second_sha']
 a=np.asarray(Image.open(ap).convert('RGB'));b=np.asarray(Image.open(bp).convert('RGB'))
 result={k:m[k] for k in ('id','family','category','kind')}
 for name,func in [('strict',lambda:old(ap,bp,a,b)),('phase',lambda:phase(a,b)),('central',lambda:central(a,b)),('candidate',lambda:search(a,b))]:
  start=time.monotonic();r=func();r['seconds']=time.monotonic()-start
  result[name]={'output':r,'grade':grade(m,r)}
 return result
def summary(rs):
 for group in ('real','controlled'):
  rows=[r for r in rs if (r['kind'].startswith('controlled'))==(group=='controlled')]
  print(group)
  for name in ('strict','phase','central','candidate'):
   pos=[r for r in rows if r['kind'].endswith('positive')]
   neg=[r for r in rows if not r['kind'].endswith('positive')]
   times=[r[name]['output']['seconds'] for r in rows]
   print(name,'correct',sum(r[name]['grade']['correct'] for r in pos),'/',len(pos),'false-positive/negative',sum(r[name]['grade']['false'] for r in pos),sum(r[name]['grade']['false'] for r in neg),'negative',len(neg),'median/max',float(np.median(times)),max(times))
  for family in sorted({r['family'] for r in rows if r['kind'].endswith('positive')}):
   rr=[r for r in rows if r['family']==family and r['kind'].endswith('positive')]
   print(family,len(rr),*[sum(r[n]['grade']['correct'] for r in rr) for n in ('strict','phase','central','candidate')])
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('fixtures',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
 m=json.loads(Path(__file__).with_name('freeze.json').read_text())
 with a.out.open('w') as f:
  for pair in m['pairs']:
   result=run(pair,a.fixtures);f.write(json.dumps(result)+'\n');f.flush()
   print(pair['id'],{n:[result[n]['output']['status'],result[n]['output'].get('offset'),result[n]['output'].get('reason'),round(result[n]['output']['seconds'],3),result[n]['grade']] for n in ('strict','phase','central','candidate')},flush=True)
 summary([json.loads(s) for s in a.out.read_text().splitlines()])
