"""Strong direct caller recipe: exact complete count with a bounded displayed prefix."""
import numpy as np,cv2

def direct_compact(q,r,preview=128):
 h,w=q.shape[:2];rh,rw=r.shape[:2];oh,ow=rh-h+1,rw-w+1
 if oh<=0 or ow<=0:return {'count':0,'boxes':[]}
 if np.all(q==q[0,0]):
  color=tuple(map(int,q[0,0]));bad=(cv2.inRange(r,color,color)==0).astype(np.uint8)
  s=cv2.integral(bad,sdepth=cv2.CV_32S)
  # Process row-by-row: no O(number of matches) coordinate storage.
  count=0;boxes=[]
  for y in range(oh):
   ys=s[y+h,w:]-s[y,w:]-s[y+h,:-w]+s[y,:-w]==0
   count+=int(np.count_nonzero(ys))
   if len(boxes)<preview:
    boxes.extend([int(x),y,int(x+w),y+h]for x in np.flatnonzero(ys)[:preview-len(boxes)])
  return {'count':count,'boxes':boxes}
 coords=list(dict.fromkeys((y,x)for y in (0,h//2,h-1)for x in (0,w//2,w-1)))
 colors,n=np.unique(q.reshape(-1,3),axis=0,return_counts=True)
 for i in np.argsort(n,kind='stable')[:4]:
  y,x=np.argwhere(np.all(q==colors[i],axis=2))[0];coords.append((int(y),int(x)))
 keep=np.ones((oh,ow),bool)
 for y,x in dict.fromkeys(coords):
  color=tuple(map(int,q[y,x]));keep &= cv2.inRange(r[y:y+oh,x:x+ow],color,color)!=0
  if not keep.any():return {'count':0,'boxes':[]}
 count=0;boxes=[]
 for y in range(oh):
  for x in np.flatnonzero(keep[y]):
   if np.array_equal(q,r[y:y+h,x:x+w]):
    count+=1
    if len(boxes)<preview:boxes.append([int(x),y,int(x+w),y+h])
 return {'count':count,'boxes':boxes}
