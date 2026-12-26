"""Research-only bounded same-size, polarity-invariant edge correspondence."""
from __future__ import annotations
import cv2
import numpy as np

MIN_SIDE=16
MAX_SIDE=1600
MAX_PIXELS=2_000_000
PROPOSAL_CAP=128
MIN_EDGES=32
RADIUS=1.0

def gray(rgb):
    return cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)

def edge(image):
    e=cv2.Canny(image,45,135,L2gradient=True).astype(bool)
    e[:2]=False;e[-2:]=False;e[:,:2]=False;e[:,-2:]=False
    return e

def gradient(image,blur=False):
    f=cv2.GaussianBlur(image,(3,3),.6).astype(np.float32)
    gx=cv2.Sobel(f,cv2.CV_32F,1,0,ksize=3)
    gy=cv2.Sobel(f,cv2.CV_32F,0,1,ksize=3)
    a=np.stack([np.minimum(np.abs(gx)/128,1),np.minimum(np.abs(gy)/128,1)],axis=-1)
    return cv2.blur(a,(3,3)) if blur else a

def canny_feature(image,blur=False):
    e=edge(image).astype(np.float32)
    return cv2.blur(e,(3,3)) if blur else e

def scoremap(ref,query,method):
    return cv2.matchTemplate(ref,query,method)

def local_peaks(score,threshold):
    keep=np.isfinite(score)&(score>=threshold)&(score==cv2.dilate(score,np.ones((3,3),np.uint8)))
    count=int(keep.sum())
    if count>PROPOSAL_CAP:
        return None,count
    ys,xs=np.nonzero(keep)
    return [(int(x),int(y),float(score[y,x])) for x,y in zip(xs,ys)],count

def directed(q,r):
    if not np.any(q) or not np.any(r): return 0.0
    d=cv2.distanceTransform((~r).astype(np.uint8),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    return float((d[q]<=RADIUS).mean())

def unit_gradient(image):
    f=cv2.GaussianBlur(image,(3,3),.6).astype(np.float32)
    x=cv2.Sobel(f,cv2.CV_32F,1,0,ksize=3)
    y=cv2.Sobel(f,cv2.CV_32F,0,1,ksize=3)
    m=np.maximum(np.hypot(x,y),1e-6)
    return np.stack([x/m,y/m],axis=-1)

def oriented(a,b,ua,ub):
    # Absolute dot makes an inverted light/dark edge the same orientation.
    # Only one-pixel axial displacement is allowed, not arbitrary warping.
    hits=np.zeros(a.shape,bool)
    h,w=a.shape
    for dx,dy in [(0,0),(-1,0),(1,0),(0,-1),(0,1)]:
        xa,xb=max(0,-dx),min(w,w-dx)
        ya,yb=max(0,-dy),min(h,h-dy)
        left=ua[ya:yb,xa:xb]
        right=ub[ya+dy:yb+dy,xa+dx:xb+dx]
        ok=np.abs((left*right).sum(axis=2))>=.85
        hits[ya:yb,xa:xb]|=ok&b[ya+dy:yb+dy,xa+dx:xb+dx]
    return float(hits[a].mean()) if a.any() else 0.0,hits

def tile_support(q,r,qhit,rhit):
    rows,cols=set(),set()
    informative=passed=0
    for i,y_indices in enumerate(np.array_split(np.arange(q.shape[0]),4)):
        for j,x_indices in enumerate(np.array_split(np.arange(q.shape[1]),4)):
            ys=slice(int(y_indices[0]),int(y_indices[-1])+1)
            xs=slice(int(x_indices[0]),int(x_indices[-1])+1)
            a,b=q[ys,xs],r[ys,xs]
            if a.sum()<8 and b.sum()<8:continue
            informative+=1
            if a.sum()>=8 and b.sum()>=8 and qhit[ys,xs][a].mean()>=.65 and rhit[ys,xs][b].mean()>=.65:
                passed+=1;rows.add(i);cols.add(j)
    return {"informative":informative,"supported":passed,"rows":len(rows),"columns":len(cols)}

def witness(qgray,rgray,qe,method):
    re=edge(rgray)
    if min(int(qe.sum()),int(re.sum()))<MIN_EDGES:return None
    qr,rq=directed(qe,re),directed(re,qe)
    result={"query_edges":int(qe.sum()),"reference_edges":int(re.sum()),"query_support":qr,"reference_support":rq}
    if method=="candidate":
        if min(qr,rq)<.78:return None
        uq,ur=unit_gradient(qgray),unit_gradient(rgray)
        oq,qhit=oriented(qe,re,uq,ur)
        oro,rhit=oriented(re,qe,ur,uq)
        tiles=tile_support(qe,re,qhit,rhit)
        if min(oq,oro)<.76 or tiles["supported"]<4 or tiles["rows"]<2 or tiles["columns"]<2 or tiles["supported"]<.60*tiles["informative"]:
            return None
        result.update({"query_orientation_support":oq,"reference_orientation_support":oro,"tiles":tiles})
    elif min(qr,rq)<.80:
        return None
    return result

def search(query,reference,method):
    """One same-size integer placement or abstain; no semantic inference."""
    q,r=gray(query),gray(reference)
    h,w=q.shape; rh,rw=r.shape
    def refusal(reason,**kw):return {"status":"abstain","reason":reason,"matches":[],**kw}
    if min(w,h)<MIN_SIDE or max(w,h,rw,rh)>MAX_SIDE or max(w*h,rw*rh)>MAX_PIXELS or h>rh or w>rw:
        return refusal("input_scope")
    qe=edge(q)
    if int(qe.sum())<MIN_EDGES or np.std(q)<5:return refusal("low_texture")
    maps=[]
    if method=="candidate":
        maps.append((scoremap(gradient(r,True),gradient(q,True),cv2.TM_CCORR_NORMED),.76))
        maps.append((scoremap(canny_feature(r,True),canny_feature(q,True),cv2.TM_CCORR_NORMED),.76))
    elif method=="gradient":
        maps.append((scoremap(gradient(r),gradient(q),cv2.TM_CCORR_NORMED),.80))
    elif method=="canny":
        maps.append((scoremap(canny_feature(r),canny_feature(q),cv2.TM_CCORR_NORMED),.76))
    elif method=="gray":
        s=scoremap(r,q,cv2.TM_CCOEFF_NORMED)
        maps.append((np.abs(s),.90))
    else:raise ValueError(method)
    proposals={}
    raw=0
    for scores,threshold in maps:
        peaks,count=local_peaks(scores,threshold);raw+=count
        if peaks is None or raw>PROPOSAL_CAP:return refusal("proposal_cap",proposal_count=raw)
        for x,y,s in peaks:proposals[x,y]=max(s,proposals.get((x,y),0))
    verified=[]
    for (x,y),s in sorted(proposals.items(),key=lambda v:(-v[1],v[0][1],v[0][0])):
        ev=witness(q,r[y:y+h,x:x+w],qe,method)
        if ev is not None:
            verified.append({"box_pixels":[x,y,x+w,y+h],"proposal_score":s,**ev})
    distinct=[]
    for m in sorted(verified,key=lambda m:(-min(m["query_support"],m["reference_support"]),-m["proposal_score"],m["box_pixels"])):
        x,y=m["box_pixels"][:2]
        if any(abs(x-n["box_pixels"][0])<=2 and abs(y-n["box_pixels"][1])<=2 for n in distinct):continue
        distinct.append(m)
    if len(distinct)>1:return refusal("competing_placements",proposal_count=raw,verified=distinct)
    if not distinct:return refusal("insufficient_edge_support",proposal_count=raw)
    return {"status":"matched","matches":distinct,"proposal_count":raw}
