from pathlib import Path
from PIL import Image
import hashlib,json,sys,time,resource
import numpy as np,cv2,blindsight
from blindsight.image_relation import _exact_translation_duplicates
from oracle import exact_oracle,result,scalar

def bounded_rows(q,r):
 h,w=q.shape[:2];rh,rw=r.shape[:2]
 if h>rh or w>rw:return dict(status='complete',boxes=[],count=0,row_matches=0,full_checks=0,checked_pixels=0)
 transitions=np.count_nonzero(np.any(q[:,1:]!=q[:,:-1],axis=2),axis=1)
 anchor=int(np.argmax(transitions));opp=np.arange(h//2,h) if anchor<h//2 else np.arange(0,h//2);second=int(opp[np.argmax(transitions[opp])]) if opp.size else anchor
 needle=q[anchor].tobytes();second_row=q[second].tobytes();boxes=[];rows=checks=pixels=0
 def capped(status):
  return dict(status=status,boxes=boxes,verified_lower_bound=len(boxes),row_matches=rows,full_checks=checks,checked_pixels=pixels)
 for y in range(rh-h+1):
  row=r[y+anchor].tobytes();start=0
  while True:
   offset=row.find(needle,start)
   if offset<0:break
   start=(offset//3+1)*3
   if rows>=8192:return capped('work_cap')
   rows+=1
   if offset%3:continue
   x=offset//3
   if r[y+second,x:x+w].tobytes()!=second_row:continue
   if checks>=128 or pixels+h*w>16_000_000:return capped('work_cap')
   checks+=1;pixels+=h*w
   if np.array_equal(q,r[y:y+h,x:x+w]):
    if len(boxes)>=128:return {**capped('result_cap'),'verified_lower_bound':len(boxes)+1}
    boxes.append([x,y,x+w,y+h])
 return dict(status='complete',boxes=boxes,count=len(boxes),row_matches=rows,full_checks=checks,checked_pixels=pixels)

def direct_cv(q,r):
 h,w=q.shape[:2];rh,rw=r.shape[:2];oh,ow=rh-h+1,rw-w+1
 if oh<=0 or ow<=0:return np.empty((0,2),np.int32)
 if np.all(q==q[0,0]):
  col=tuple(map(int,q[0,0]));mask=(cv2.inRange(r,col,col)==0).astype(np.uint8)
  s=cv2.integral(mask,sdepth=cv2.CV_32S)
  return np.argwhere(s[h:,w:]-s[:-h,w:]-s[h:,:-w]+s[:-h,:-w]==0).astype(np.int32)
 # Exact masked anchors, rank rarity using query palette counts; independent from row-search.
 coords=list(dict.fromkeys((y,x)for y in (0,h//2,h-1)for x in (0,w//2,w-1)))
 colors,n=np.unique(q.reshape(-1,3),axis=0,return_counts=True)
 for i in np.argsort(n,kind='stable')[:4]:
  y,x=np.argwhere(np.all(q==colors[i],axis=2))[0];coords.append((int(y),int(x)))
 keep=np.ones((oh,ow),bool)
 for y,x in dict.fromkeys(coords):
  col=tuple(map(int,q[y,x]));keep &= cv2.inRange(r[y:y+oh,x:x+ow],col,col)!=0
  if not keep.any():break
 pts=[(y,x)for y,x in np.argwhere(keep)if np.array_equal(q,r[y:y+h,x:x+w])]
 return np.asarray(pts,dtype=np.int32).reshape(-1,2)

def timed(f):
 t=time.perf_counter()
 try:z=f()
 except Exception as e:z={'exception':type(e).__name__,'message':str(e).replace(str(Path.cwd()),'[study]')}
 return z,(time.perf_counter()-t)*1000

def load(c):
 with Image.open(c['query'])as q,Image.open(c['reference'])as r:return np.asarray(q.convert('RGB')),np.asarray(r.convert('RGB'))

def main():
 rng=np.random.default_rng(222);controls=[]
 for i in range(1000):
  h,w=map(int,rng.integers(1,17,size=2));r=rng.integers(0,4,size=(h,w,3),dtype=np.uint8);qh,qw=map(int,rng.integers(1,10,size=2))
  if i%5==0:r[:]=i%3;q=np.full((qh,qw,3),i%3,np.uint8)
  elif qh<=h and qw<=w and i%2==0:q=r[:qh,:qw].copy()
  else:q=rng.integers(0,4,size=(qh,qw,3),dtype=np.uint8)
  a=scalar(q,r);b=direct_cv(q,r);assert np.array_equal(a,b)
  z=bounded_rows(q,r);boxes=result(a,q.shape)['preview_first128'];assert z['boxes']==boxes[:len(z['boxes'])]
  if z['status']=='complete':assert z['count']==len(a)
  else:assert z['verified_lower_bound']<=len(a)
  controls.append(z['status'])
 print('1000 scalar/direct/bounded controls', {x:controls.count(x)for x in set(controls)},flush=True)
 cases=json.loads(Path('corpus-freeze.json').read_text())['cases']+json.loads(Path('derived-freeze.json').read_text())
 oracle={z['id']:z for z in json.loads(Path('oracle-freeze.json').read_text())}
 records=[]
 for c in cases:
  old,ot=timed(lambda:blindsight.find_occurrences(c['query'],c['reference']))
  loc,lt=timed(lambda:blindsight.locate_image(c['query'],c['reference']))
  rec=dict(id=c['id'],scope=c['scope'],old=old,old_ms=ot,locator=loc,locator_ms=lt)
  if c['scope']=='admitted':
   q,r=load(c);b,bt=timed(lambda:bounded_rows(q,r));d,dt=timed(lambda:direct_cv(q,r));direct=result(d,q.shape)
   expected=oracle[c['id']];assert direct['count']==expected['count'] and direct['coordinate_digest_yx_int32_le']==expected['coordinate_digest_yx_int32_le'],c['id']
   assert b['boxes']==expected['preview_first128'][:len(b['boxes'])],c['id']
   if b['status']=='complete':assert b['count']==expected['count'],c['id']
   else:assert b['verified_lower_bound']<=expected['count']
   dup,dupt=timed(lambda:_exact_translation_duplicates(q,r))
   rec.update(bounded=b,bounded_ms=bt,direct=direct,direct_ms=dt,private=dup,private_ms=dupt)
  records.append(rec);print(c['id'],old.get('status',old.get('exception')),len(old.get('matches',[])),loc.get('status',loc.get('exception')),rec.get('bounded',{}).get('status'),rec.get('bounded',{}).get('count',rec.get('bounded',{}).get('verified_lower_bound')),flush=True)
  Path('comparison.partial.json').write_text(json.dumps(records,indent=2)+'\n')
 Path('comparison.json').write_text(json.dumps(records,indent=2)+'\n')
 print('all',len(records),flush=True)
if __name__=='__main__': main()
