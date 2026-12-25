"""Fixed full-raster appearance witness; no semantic classification."""
import numpy as np
import cv2

def textured(q):
 a=q.astype(np.int16)
 return float(q.reshape(-1,3).std(axis=0).max()) >=8 and sum(int(np.count_nonzero(np.max(np.abs(np.diff(a,axis=ax)),axis=2)>=16)) for ax in (0,1))>=8

def local_peaks(score,threshold,cap=1024):
 keep=np.isfinite(score)&(score>=threshold)&(score==cv2.dilate(score,np.ones((3,3),np.uint8)))
 n=int(keep.sum())
 if n>cap:return None,n
 ys,xs=np.nonzero(keep)
 return [(int(x),int(y),float(score[y,x])) for x,y in zip(xs,ys)],n

def overlaps(a,b):
 return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])

def search(q,r):
 h,w=q.shape[:2];rh,rw=r.shape[:2]
 def abstain(reason,n=0):return {'status':'abstain','reason':reason,'matches':[],'proposal_count':n}
 if min(h,w)<8 or max(h,w)>256 or max(rh,rw)>4096 or rh*rw>8_000_000:return abstain('input_cap')
 if h>rh or w>rw:return {'status':'no_match','matches':[],'proposal_count':0}
 if not textured(q):return abstain('low_texture')
 score=cv2.matchTemplate(r,q,cv2.TM_CCOEFF_NORMED)
 peaks,n=local_peaks(score,.93)
 if peaks is None:return abstain('proposal_cap',n)
 q=q.astype(np.int16);verified=[]
 for x,y,s in peaks:
  err=np.abs(q-r[y:y+h,x:x+w].astype(np.int16))
  mae=float(err.mean());changed=float((err.max(axis=2)>35).mean())
  if mae>6 or changed>.01:continue
  worst=max(float(t.mean()) for row in np.array_split(err,4,axis=0) for t in np.array_split(row,4,axis=1))
  if worst>10:continue
  verified.append({'box':[x,y,x+w,y+h],'correlation':s,'mean_rgb_error':mae,'fraction_max_channel_error_gt35':changed,'worst_tile_mean_rgb_error':worst})
 distinct=[]
 for m in sorted(verified,key=lambda v:(v['mean_rgb_error'],-v['correlation'],v['box'][1],v['box'][0])):
  x,y=m['box'][:2]
  if any(abs(x-p['box'][0])<=2 and abs(y-p['box'][1])<=2 for p in distinct):continue
  if any(overlaps(m['box'],p['box']) for p in distinct):return abstain('ambiguous_overlap',n)
  distinct.append(m)
  if len(distinct)>128:return abstain('result_cap',n)
 return {'status':'matches' if distinct else 'no_match','matches':sorted(distinct,key=lambda m:(m['box'][1],m['box'][0])),'proposal_count':n}
