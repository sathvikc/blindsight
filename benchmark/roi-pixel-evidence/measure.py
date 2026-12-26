"""Research recipe; no production pixel-agreement API or detector added."""
from __future__ import annotations
from fractions import Fraction
import math

import cv2
import numpy as np
from blindsight import map_region, measure_region_retention
from blindsight.image_changes import _near_difference, _working_matrix

# Reuse the established local RGB thresholds. This is an experimental QA
# alarm rule, not a changed/unchanged truth or content-preservation criterion.
SIGMA=1.2
THRESHOLD=19.
MIN_STRONG=16
MIN_FRACTION=.002
MIN_CHECKED=64
def mask_center(normalized, region, shape):
    """Half-open center membership in the represented normalized transform."""
    h,w=shape
    y,x=np.ogrid[:h,:w]
    x=(x+.5)/w;y=(y+.5)/h
    a,b,c=normalized[0];d,e,f=normalized[1]
    X=a*x+b*y+c;Y=d*x+e*y+f
    l,t,r,v=region
    mask=(X>=l)&(X<r)&(Y>=t)&(Y<v)
    # Resolve borderline floating-point ties as exact represented rational
    # comparisons. The matrix is from the bounded fitted implementation.
    near=(abs(X-l)<1e-12)|(abs(X-r)<1e-12)|(abs(Y-t)<1e-12)|(abs(Y-v)<1e-12)
    if near.any():
        a,b,c,d,e,f=map(Fraction,(a,b,c,d,e,f));l,t,r,v=map(Fraction,(l,t,r,v))
        for iy,ix in zip(*np.where(near)):
            u=Fraction(int(ix)*2+1,2*w);z=Fraction(int(iy)*2+1,2*h)
            X=a*u+b*z+c;Y=d*u+e*z+f
            mask[iy,ix]=l<=X<r and t<=Y<v
    return mask

def residual(q,r,M):
    h,w=q.shape[:2];rh,rw=r.shape[:2]
    # Reference sampling in query pixel-center coordinates, not an equality
    # check of native pixels under arbitrary rotation or scale.
    aligned=cv2.warpAffine(r,M,(w,h),flags=cv2.WARP_INVERSE_MAP|cv2.INTER_LINEAR)
    valid=cv2.warpAffine(np.ones((rh,rw),np.uint8),M,(w,h),flags=cv2.WARP_INVERSE_MAP|cv2.INTER_NEAREST)
    s=float(np.linalg.svd(M[:,:2],compute_uv=False).min())
    if not .25<=s<=4: return None
    # 4px explicit Gaussian support, 1px local tolerance, conservative
    # bilinear source-pixel support converted back into query-space pixels.
    margin=5+math.ceil(math.sqrt(2)/s)
    kernel=np.ones((2*margin+1,2*margin+1),np.uint8)
    valid=cv2.erode(valid,kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool)
    a=cv2.GaussianBlur(q,(9,9),SIGMA).astype(np.float32)
    b=cv2.GaussianBlur(aligned,(9,9),SIGMA).astype(np.float32)
    error=np.maximum(_near_difference(a,b),_near_difference(b,a))
    raw=cv2.absdiff(q,aligned).mean(2)
    return {"error":error,"raw":raw,"valid":valid,"kernel":kernel,"margin":margin}

def summarize(mask,data):
    # Ensure filter and neighbor support does not extend outside the requested
    # region. Thus this deliberately cannot claim to measure the boundary strip.
    internal=cv2.erode(mask.astype(np.uint8),data["kernel"],borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool)
    n=int(internal.sum());total=int(mask.sum())
    if n<MIN_CHECKED:return {"status":"abstain","reason":"insufficient_interior_samples","roi_centers":total,"checked_centers":n}
    if not data["valid"][internal].all():
        return {"status":"abstain","reason":"unchecked_sampling_support","roi_centers":total,"checked_centers":int((internal&data["valid"]).sum())}
    v=data["error"][internal];raw=data["raw"][internal]
    strong=(data["error"]>=THRESHOLD)&internal
    _,_,stats,_=cv2.connectedComponentsWithStats(strong.astype(np.uint8),connectivity=8)
    largest=int(stats[1:,cv2.CC_STAT_AREA].max()) if len(stats)>1 else 0
    alarm=largest>=max(MIN_STRONG,math.ceil(n*MIN_FRACTION))
    y,x=np.unravel_index(int(np.where(internal,data["error"],-1).argmax()),mask.shape)
    return {"status":"measured","roi_centers":total,"checked_centers":n,"boundary_centers_omitted":total-n,
            "strong_centers":int(strong.sum()),"largest_strong_component_centers":largest,
            "mean_local_rgb_residual":round(float(v.mean()),6),
            "p95_local_rgb_residual":round(float(np.percentile(v,95)),6),
            "max_local_rgb_residual":round(float(v.max()),6),"mean_raw_rgb_residual":round(float(raw.mean()),6),
            "p95_raw_rgb_residual":round(float(np.percentile(raw,95)),6),
            "nonzero_raw_centers":int((raw>0).sum()),"raw_above_19_centers":int((raw>=THRESHOLD).sum()),
            "witness_query_center_px":[int(x),int(y)],"study_alarm":alarm}

def recipe(q,r,comparison,region,data=None):
    retained=measure_region_retention(comparison,region)
    if retained["status"]!="fully_retained":return {"status":"abstain","reason":"coverage_"+retained["status"]},None,None
    loc=comparison["location"]
    if data is None:data=residual(q,r,_working_matrix(loc,q.shape[:2],r.shape[:2]))
    if data is None:return {"status":"abstain","reason":"unsupported_scale"},None,None
    mask=mask_center(loc["query_to_reference"],retained["reference_bbox"],q.shape[:2])
    result=summarize(mask,data)
    return result,mask,data

def manual_same_fit(q,comparison,region,data):
    mapped=map_region(comparison,region,direction="reference_to_query")
    if mapped["status"]!="mapped" or data is None:return None,None
    # Manual polygon membership in the query grid. The published mapper's
    # enclosing box is not a rotated mask; compare both uses explicitly.
    h,w=q.shape[:2];quad=np.array(mapped["target_quad"],np.float64)*[w,h]
    y,x=np.ogrid[:h,:w];x=x+.5;y=y+.5
    inside=np.ones((h,w),bool)
    for a,b in zip(quad,np.roll(quad,-1,axis=0)):
        edge=b-a
        signed=edge[0]*(y-a[1])-edge[1]*(x-a[0])
        # Clockwise image coordinate orientation. Upper/right edges excluded.
        inside&=(signed>=0) if np.array_equal(a,quad[0]) or np.array_equal(a,quad[3]) else (signed>0)
    # Existing output crop is native; all frozen query rasters fit the working cap.
    l,t,r,b=mapped["target_box_pixels"]
    bbox=np.zeros((h,w),bool);bbox[t:b,l:r]=True
    return summarize(inside,data),summarize(bbox,data)
