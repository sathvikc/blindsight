"""Measure one bright, marked quadrilateral with four witnessed boundary steps.

This is a geometric candidate, not a document classifier. It estimates a quad
with sampled inward contrast on all four edges; small gaps or corner cuts can
still pass. Off-image proposals are rejected. It does not change the OCR input.
"""
from __future__ import annotations

import numpy as np

try:
    import cv2
except ImportError:  # compatible with graceful module degradation
    cv2 = None

from ..context import ImageContext, ModuleUnavailable

NAME = "page_outline"
TITLE = "Page outline"

# Working and search bounds; full image decoding is still the context's limit.
_MAX_SIDE = 1000
_MAX_CONTOURS = 80
_MAX_PROPOSALS = 48
_MIN_AREA = .06
_MAX_AREA = .85
_MIN_STEP = 12
_MIN_EDGE_SUPPORT = .72
_MARK_LIMIT = 400


def _ordered(quad: np.ndarray) -> np.ndarray:
    q = np.asarray(quad, dtype=np.float32).reshape(4, 2)
    center = np.mean(q, axis=0)
    q = q[np.argsort(np.arctan2(q[:, 1] - center[1], q[:, 0] - center[0]))]
    return np.roll(q, -int(np.argmin(q[:, 0] + q[:, 1])), axis=0)


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    u = cv2.contourArea(a)
    v = cv2.contourArea(b)
    overlap, _ = cv2.intersectConvexConvex(a, b)
    return float(overlap / (u + v - overlap)) if u + v - overlap > 0 else 0.


def _geometric(q: np.ndarray, w: int, h: int) -> bool:
    area = cv2.contourArea(q)
    if not _MIN_AREA*w*h <= area <= _MAX_AREA*w*h:
        return False
    margin = max(5, .009*min(w, h))
    if np.any(q[:, 0] < margin) or np.any(q[:, 0] > w-1-margin) or np.any(q[:, 1] < margin) or np.any(q[:, 1] > h-1-margin):
        return False
    e = np.roll(q, -1, axis=0) - q
    lengths = np.linalg.norm(e, axis=1)
    if min(lengths) < .1*min(w,h) or max(lengths)/min(lengths) > 4:
        return False
    cosine = np.abs(np.sum(e * np.roll(e, -1, axis=0), axis=1) / (lengths * np.roll(lengths, -1)))
    return bool(np.max(cosine) < .88 and cv2.isContourConvex(q))


def _edge_support(gray: np.ndarray, q: np.ndarray):
    """At evenly spaced positions, test that the local region is brighter inwards.

    Sample two small bands on each side, rather than accepting a thin dark/bright
    printed line. Do not sample near corners or clip out-of-image witnesses.
    """
    h,w = gray.shape
    center = np.mean(q, axis=0)
    shortest = min(np.linalg.norm(np.roll(q,-1,axis=0)-q,axis=1))
    offset = float(np.clip(shortest*.015, 4, 10))
    supports=[]
    for idx in range(4):
        start,end=q[idx],q[(idx+1)%4]
        delta=end-start
        normal=np.array([-delta[1],delta[0]])/np.linalg.norm(delta)
        if np.dot(normal,center-(start+end)*.5)<0:
            normal=-normal
        pts=start[None,:]+np.linspace(.08,.92,48)[:,None]*delta
        inside=[];outside=[]
        for k in (.7,1.2,1.7):
            inner=np.rint(pts+normal*offset*k).astype(int)
            outer=np.rint(pts-normal*offset*k).astype(int)
            if (inner[:,0].min()<0 or inner[:,0].max()>=w or inner[:,1].min()<0 or inner[:,1].max()>=h
                or outer[:,0].min()<0 or outer[:,0].max()>=w or outer[:,1].min()<0 or outer[:,1].max()>=h):
                return None
            inside.append(gray[inner[:,1],inner[:,0]].astype(np.float32))
            outside.append(gray[outer[:,1],outer[:,0]].astype(np.float32))
        contrast=np.median(inside,axis=0)-np.median(outside,axis=0)
        ratio=float(np.mean(contrast>=_MIN_STEP))
        med=float(np.median(contrast))
        if ratio < _MIN_EDGE_SUPPORT or med<18:
            return None
        supports.append({"samples":48,"brighter_inward":int(np.count_nonzero(contrast>=_MIN_STEP)),"median_luma_step":round(med,2)})
    return supports


def _marks(gray: np.ndarray,q: np.ndarray):
    """Small, inexpensive perspective view for marked bright-surface evidence."""
    lengths=np.linalg.norm(np.roll(q,-1,axis=0)-q,axis=1)
    width=(lengths[0]+lengths[2])*.5; height=(lengths[1]+lengths[3])*.5
    scale=min(1.,_MARK_LIMIT/max(width,height))
    rw,rh=max(64,round(width*scale)),max(64,round(height*scale))
    t=cv2.getPerspectiveTransform(q,np.array([[0,0],[rw-1,0],[rw-1,rh-1],[0,rh-1]],np.float32))
    crop=cv2.warpPerspective(gray,t,(rw,rh),flags=cv2.INTER_LINEAR)
    mx,my=max(3,round(rw*.06)),max(3,round(rh*.06))
    crop=crop[my:-my,mx:-mx]
    med=float(np.median(crop))
    # Reject dark or highly varied surfaces; allow local shadows and marginal marks.
    if med<105 or float(np.mean(crop>=med-40))<.66:
        return None
    bh=cv2.morphologyEx(crop,cv2.MORPH_BLACKHAT,np.ones((13,13),np.uint8))
    mask=np.uint8(bh>=15)
    fraction=float(mask.mean())
    if not .002<=fraction<=.30:
        return None
    n,_,stats,centers=cv2.connectedComponentsWithStats(mask,8)
    # Ink components, not a semantic reading: require multiple marks not one large field.
    good=(stats[1:,cv2.CC_STAT_AREA]>=3)&(stats[1:,cv2.CC_STAT_AREA]<=500)&(stats[1:,cv2.CC_STAT_WIDTH]<=.35*crop.shape[1])&(stats[1:,cv2.CC_STAT_HEIGHT]<=.35*crop.shape[0])
    marks=centers[1:][good]
    if len(marks)<4:
        return None
    nrows=max(len(set(np.floor(marks[:,0]/max(1,crop.shape[1])*8).astype(int))),len(set(np.floor(marks[:,1]/max(1,crop.shape[0])*8).astype(int))))
    if nrows<3:
        return None
    return {"interior_median_luma":round(med,2),"local_dark_mark_fraction":round(fraction,5),"compact_mark_components":int(len(marks))}


def _proposals(gray: np.ndarray):
    h,w=gray.shape
    smooth=cv2.GaussianBlur(gray,(5,5),0)
    candidates=[]
    kernel=np.ones((5,5),np.uint8)
    # Two edge scales and bright-region thresholds provide complementary proposals.
    masks=[cv2.morphologyEx(cv2.Canny(smooth,lo,hi),cv2.MORPH_CLOSE,kernel)
           for lo,hi in [(28,85),(50,150)]]
    otsu,mask=cv2.threshold(smooth,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
    masks.append(cv2.morphologyEx(mask,cv2.MORPH_CLOSE,kernel))
    for threshold in (int(np.percentile(smooth,68)),int(np.percentile(smooth,82))):
        masks.append(cv2.morphologyEx(np.uint8(smooth>=threshold)*255,cv2.MORPH_CLOSE,kernel))
    for mask in masks:
        contours,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        for c in sorted(contours,key=cv2.contourArea,reverse=True)[:_MAX_CONTOURS]:
            area=cv2.contourArea(c)
            if not _MIN_AREA*w*h*.85<=area<=_MAX_AREA*w*h*1.1:continue
            for eps in (.012,.02,.032):
                approx=cv2.approxPolyDP(c,eps*cv2.arcLength(c,True),True)
                if len(approx)!=4:continue
                q=_ordered(approx)
                if not _geometric(q,w,h):continue
                if any(_iou(q,p)>.98 for p in candidates):continue
                candidates.append(q)
                if len(candidates)>_MAX_PROPOSALS:return None
    return candidates


def run(ctx: ImageContext) -> dict:
    if cv2 is None:
        raise ModuleUnavailable("needs opencv-python")
    gray=ctx.gray
    if min(gray.shape)<80:return {"status":"not_found","reason":"image_too_small"}
    h,w=gray.shape
    if max(w,h)>_MAX_SIDE:
        s=_MAX_SIDE/max(w,h);gray=cv2.resize(gray,(round(w*s),round(h*s)),interpolation=cv2.INTER_AREA)
    h,w=gray.shape
    proposals=_proposals(gray)
    if proposals is None:return {"status":"ambiguous","reason":"proposal_limit"}
    accepted=[]
    for q in proposals:
        support=_edge_support(gray,q)
        if support is None:continue
        marks=_marks(gray,q)
        if marks is None:continue
        score=min(e["brighter_inward"] for e in support)+sum(e["median_luma_step"] for e in support)/200
        accepted.append((score,q,support,marks))
    if not accepted:return {"status":"not_found","reason":"insufficient_boundary_or_mark_evidence"}
    accepted.sort(key=lambda x:x[0],reverse=True)
    _,q,support,marks=accepted[0]
    # Similar edge proposals around one object are acceptable; different plausible
    # surfaces are not silently ranked as a unique document.
    if any(_iou(q,other)<.87 for _,other,_,_ in accepted[1:]):
        return {"status":"ambiguous","reason":"multiple_supported_surfaces"}
    norm=q.astype(np.float64)/[w-1,h-1]
    pixel=norm*np.array([ctx.width-1,ctx.height-1]);lengths=np.linalg.norm(np.roll(pixel,-1,axis=0)-pixel,axis=1)
    return {"status":"located","quad":np.round(norm,7).tolist(),"edge_support":support,
            "interior_evidence":marks,
            "rectified_size_hint":[max(1,round(float((lengths[0]+lengths[2])*.5))),max(1,round(float((lengths[1]+lengths[3])*.5)))],
            "working_size":[w,h]}


def render(data: dict) -> list[str]:
    if data["status"]!="located":
        return [f'{data["status"]}: {data["reason"]}; no unique supported page quadrilateral.']
    points="; ".join(f"({x:.3f}, {y:.3f})" for x,y in data["quad"])
    size=data["rectified_size_hint"]
    return [f"Marked bright quadrilateral, normalized clockwise corners: {points}",
            f"Perspective preview size hint: {size[0]} × {size[1]} px (not physical page dimensions).",
            "Four locally measured bright-inward boundary steps; geometry only, not a proof of document identity."]
