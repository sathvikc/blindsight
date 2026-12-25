"""Frozen finite scale/quarter-turn occurrence candidate."""
import cv2,numpy as np
from blindsight.image_occurrences import _textured
SCALES=(.25,.30,1/3,.375,.4,.45,.5,.6,2/3,.72,.75,.8,1,1.25,4/3,1.5,5/3,1.75,2,2.5,3,4)
ANGLES=(0,90,180,270)
def abstain(reason,proposals=0,cells=0):
 return dict(status='abstain',reason=reason,matches=[],proposals=proposals,score_cells=cells)
def plateaus(score,maxn=256):
 keep=np.isfinite(score)&(score>=.90)&(score==cv2.dilate(score,np.ones((3,3),np.uint8)))
 n=int(keep.sum())
 if n>maxn:return None,n
 ys,xs=np.nonzero(keep);return [(int(x),int(y),float(score[y,x])) for x,y in zip(xs,ys)],n
def inter(a,b):return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
def area(a):return (a[2]-a[0])*(a[3]-a[1])
def iou(a,b):
 n=inter(a,b);return n/(area(a)+area(b)-n)
def same_locus(a,b):
 lim=max(3,.08*min(a[2]-a[0],a[3]-a[1],b[2]-b[0],b[3]-b[1]))
 return iou(a,b)>=.7 and all(abs((a[k]+a[k+2]-b[k]-b[k+2])/2)<=lim for k in (0,1))
def quad(box,angle):
 x,y,x1,y1=box;cs=[[x,y],[x1,y],[x1,y1],[x,y1]];k=angle//90;return cs[k:]+cs[:k]
def search(q,r,naive=False):
 h,w=q.shape[:2];rh,rw=r.shape[:2]
 if min(h,w)<8 or max(h,w)>256 or max(rh,rw)>1600 or rh*rw>1_800_000:return abstain('input_cap')
 if not _textured(q):return abstain('low_texture')
 dims=set();specs=[];cells=0
 for s in SCALES:
  tw,th=round(w*s),round(h*s)
  if min(tw,th)<8 or max(tw,th)>384:continue
  for angle in ANGLES:
   key=(tw,th,angle)
   if key in dims:continue
   dims.add(key)
   pw,ph=(th,tw) if angle in (90,270) else (tw,th)
   if pw>rw or ph>rh:continue
   cells+=(rw-pw+1)*(rh-ph+1);specs.append((s,tw,th,angle))
 if cells>80_000_000:return abstain('score_cell_cap',cells=cells)
 proposed=0;verified=[]
 gray_r=cv2.cvtColor(r,cv2.COLOR_RGB2GRAY) if naive else None
 for s,tw,th,angle in specs:
  template=cv2.resize(q,(tw,th),interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_CUBIC) if (tw,th)!=(w,h) else q
  template=np.ascontiguousarray(np.rot90(template,-angle//90));ph,pw=template.shape[:2]
  if not _textured(template):continue
  score=cv2.matchTemplate(gray_r,cv2.cvtColor(template,cv2.COLOR_RGB2GRAY),cv2.TM_CCOEFF_NORMED) if naive else cv2.matchTemplate(r,template,cv2.TM_CCOEFF_NORMED)
  peaks,n=plateaus(score);proposed+=n
  if peaks is None or proposed>4096:return abstain('proposal_cap',proposed,cells)
  if not naive:t_blur=cv2.GaussianBlur(template,(3,3),.6).astype(np.int16);raw=template.astype(np.int16)
  for x,y,cor in peaks:
   box=[x,y,x+pw,y+ph]
   rec=dict(box=box,rotation=angle,nominal_scale=s,correlation=cor,quad=quad(box,angle),resized_size=[tw,th])
   if not naive:
    patch=r[y:y+ph,x:x+pw];err=np.abs(raw-patch.astype(np.int16))
    frac=float((err.max(axis=2)>64).mean())
    if frac>.03:continue
    e=np.abs(t_blur-cv2.GaussianBlur(patch,(3,3),.6).astype(np.int16))
    mean=float(e.mean())
    if mean>8:continue
    worst=max(float(cell.mean()) for row in np.array_split(e,4,axis=0) for cell in np.array_split(row,4,axis=1))
    if worst>18:continue
    rec.update(mean_error=mean,raw_changed_fraction=frac,worst_tile_error=worst)
   verified.append(rec)
 out=[]
 for m in sorted(verified,key=lambda v:(v.get('mean_error',0),-v['correlation'],v['box'][1],v['box'][0],v['rotation'],v['resized_size'])):
  b=m['box'];suppressed=False
  for p in out:
   a=p['box'];overlap=inter(a,b)
   if same_locus(a,b):
    if not naive and m['rotation']!=p['rotation'] and m['mean_error']-p['mean_error']<=1:
     return abstain('orientation_ambiguity',proposed,cells)
    suppressed=True;break
   if overlap>.2*min(area(a),area(b)):
    if not naive:return abstain('overlapping_placements',proposed,cells)
    suppressed=True;break
  if suppressed:continue
  out.append(m)
  if len(out)>128:return abstain('result_cap',proposed,cells)
 return dict(status='matches' if out else 'no_match',matches=sorted(out,key=lambda v:(v['box'][1],v['box'][0])),proposals=proposed,score_cells=cells)
