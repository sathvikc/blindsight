import numpy as np,cv2
from direct_compact import direct_compact

def vector_bounded(q,r):
 h,w=q.shape[:2];rh,rw=r.shape[:2];oh,ow=rh-h+1,rw-w+1
 def complete(count,boxes,checks=0,pixels=0):
  return dict(status='complete',count=count,boxes=boxes,preview_truncated=count>len(boxes),full_checks=checks,checked_pixels=pixels)
 if oh<=0 or ow<=0:return complete(0,[])
 if np.all(q==q[0,0]):
  z=direct_compact(q,r);return complete(z['count'],z['boxes'])
 coords=list(dict.fromkeys((y,x)for y in (0,h//2,h-1)for x in (0,w//2,w-1)))
 colors,n=np.unique(q.reshape(-1,3),axis=0,return_counts=True)
 for i in np.argsort(n,kind='stable')[:4]:
  y,x=np.argwhere(np.all(q==colors[i],axis=2))[0];coords.append((int(y),int(x)))
 keep=np.ones((oh,ow),bool)
 for y,x in dict.fromkeys(coords):
  color=tuple(map(int,q[y,x]));keep &= cv2.inRange(r[y:y+oh,x:x+ow],color,color)!=0
  if not keep.any():return complete(0,[])
 count=checks=pixels=0;boxes=[]
 for y in range(oh):
  for x in np.flatnonzero(keep[y]):
   if checks>=8192 or pixels+h*w>16_000_000:
    return dict(status='incomplete',reason='work_cap',verified_count_lower_bound=count,boxes=boxes,preview_truncated=count>len(boxes),full_checks=checks,checked_pixels=pixels)
   checks+=1;pixels+=h*w
   if np.array_equal(q,r[y:y+h,x:x+w]):
    count+=1
    if len(boxes)<128:boxes.append([int(x),y,int(x+w),y+h])
 return complete(count,boxes,checks,pixels)
