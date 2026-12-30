"""Independent all-offset exact RGB8 oracle; no library matcher or float correlation."""
import numpy as np
import hashlib

def exact_oracle(q,r):
 h,w=q.shape[:2];rh,rw=r.shape[:2];oh,ow=rh-h+1,rw-w+1
 if oh<=0 or ow<=0:return np.empty((0,2),dtype=np.int32)
 if np.all(q==q[0,0]):
  # Rectangular integral count of unequal source pixels for a constant patch.
  bad=np.any(r!=q[0,0],axis=2);s=np.pad(bad.cumsum(axis=0,dtype=np.int64).cumsum(axis=1,dtype=np.int64),((1,0),(1,0)))
  count=s[h:,w:]-s[:-h,w:]-s[h:,:-w]+s[:-h,:-w]
  return np.argwhere(count==0).astype(np.int32)
 keep=np.ones((oh,ow),bool)
 # Fixed anchor grid plus first occurrence of up to four distinct colors.
 # No row search, no correlation, independent of prototype's row selection.
 coords=list(dict.fromkeys((y,x)for y in (0,h//2,h-1)for x in (0,w//2,w-1)))
 colors=np.unique(q.reshape(-1,3),axis=0)
 for color in colors[:4]:
  a=np.argwhere(np.all(q==color,axis=2));coords.append(tuple(a[0]))
 for y,x in dict.fromkeys(coords):
  keep &= np.all(r[y:y+oh,x:x+ow]==q[y,x],axis=2)
  if not keep.any():return np.empty((0,2),dtype=np.int32)
 if keep.sum()==0:return np.empty((0,2),dtype=np.int32)
 matches=[]
 for y,x in np.argwhere(keep):
  if np.array_equal(r[y:y+h,x:x+w],q):matches.append((y,x))
 return np.asarray(matches,dtype=np.int32).reshape(-1,2)

def scalar(q,r):
 h,w=q.shape[:2];rh,rw=r.shape[:2];pts=[]
 for y in range(rh-h+1):
  for x in range(rw-w+1):
   if all(tuple(map(int,q[j,i]))==tuple(map(int,r[y+j,x+i]))for j in range(h)for i in range(w)):pts.append((y,x))
 return np.asarray(pts,dtype=np.int32).reshape(-1,2)

def result(coords,qshape):
 h,w=qshape[:2];return {'count':int(len(coords)),'coordinate_digest_yx_int32_le':hashlib.sha256(coords.astype('<i4',copy=False).tobytes()).hexdigest(),'preview_first128':[[int(x),int(y),int(x+w),int(y+h)]for y,x in coords[:128]]}

if __name__=='__main__':
 rng=np.random.default_rng(1337);n=0
 for i in range(500):
  h,w=map(int,rng.integers(1,14,size=2));r=rng.integers(0,3,size=(h,w,3),dtype=np.uint8);qh,qw=map(int,rng.integers(1,10,size=2));
  if i%3==0:q=np.full((qh,qw,3),i%3,np.uint8)
  elif qh<=h and qw<=w and i%2==0:q=r[:qh,:qw].copy()
  else:q=rng.integers(0,3,size=(qh,qw,3),dtype=np.uint8)
  a=exact_oracle(q,r);b=scalar(q,r);assert np.array_equal(a,b),(i,a,b);n+=1
 print(n,'scalar all-offset cases exact')
