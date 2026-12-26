"""Evaluate the frozen ROI study against public composition and independent OpenCV."""
from __future__ import annotations
from collections import Counter,defaultdict
from hashlib import sha256
import json,math
from pathlib import Path
from statistics import median
import sys,time

import cv2
import numpy as np
from PIL import Image
from blindsight import compare_images
from blindsight.image_relation import _load_working_image
from measure import recipe,residual,summarize,manual_same_fit,mask_center
HERE=Path(__file__).resolve().parent
ASSETS,OUT=map(Path,sys.argv[1:3])
OUT.mkdir(parents=True,exist_ok=True)
cv2.setNumThreads(1);cv2.setRNGSeed(14419);cv2.ocl.setUseOpenCL(False)
def digest(p):return sha256(p.read_bytes()).hexdigest()
def write(path,value):path.write_text(json.dumps(value,indent=2)+"\n")
def read_rgb(path):
    with Image.open(path) as im:
        if getattr(im,"n_frames",1)!=1:return None
        return np.asarray(im.convert("RGB")).copy()
def duplicates(q,r):
    h,w=q.shape[:2];rh,rw=r.shape[:2]
    if h>rh or w>rw:return False
    # Grayscale squared-error proposal plus independent exact RGB verification.
    # Tolerant proposal accommodates float32 accumulation in the score.
    a=cv2.cvtColor(q,cv2.COLOR_RGB2GRAY);b=cv2.cvtColor(r,cv2.COLOR_RGB2GRAY)
    scores=cv2.matchTemplate(b,a,cv2.TM_SQDIFF_NORMED)
    hits=np.argwhere(scores<=2e-5)
    if len(hits)>128:return None
    exact=0
    for y,x in hits:
        if np.array_equal(q,r[y:y+h,x:x+w]):
            exact+=1
            if exact==2:return True
    return False
def independently_fit(q,r):
    if q is None or r is None:return None,"unsupported_animation"
    if min(*q.shape[:2],*r.shape[:2])<32:return None,"small_image"
    a=cv2.cvtColor(q,cv2.COLOR_RGB2GRAY);b=cv2.cvtColor(r,cv2.COLOR_RGB2GRAY)
    sift=cv2.SIFT_create(nfeatures=3000)
    kp,des=sift.detectAndCompute(a,None);kr,der=sift.detectAndCompute(b,None)
    if des is None or der is None:return None,"no_features"
    matcher=cv2.BFMatcher(cv2.NORM_L2)
    matches=matcher.knnMatch(des,der,k=2);reverse={m.queryIdx:m.trainIdx for m in matcher.match(der,des)}
    good={}
    for two in matches:
        if len(two)!=2:continue
        m,n=two
        if m.distance<.75*n.distance and reverse.get(m.trainIdx)==m.queryIdx and (m.trainIdx not in good or m.distance<good[m.trainIdx].distance):
            good[m.trainIdx]=m
    if len(good)<8:return None,"insufficient_matches"
    x=np.asarray([kp[m.queryIdx].pt for m in good.values()],np.float64)
    y=np.asarray([kr[m.trainIdx].pt for m in good.values()],np.float64)
    M,mask=cv2.estimateAffinePartial2D(x,y,method=cv2.RANSAC,ransacReprojThreshold=3,maxIters=3000,confidence=.995,refineIters=10)
    if M is None or mask is None:return None,"unsupported_fit"
    mask=mask.ravel().astype(bool)
    if mask.sum()<8 or mask.mean()<.35:return None,"low_inlier_support"
    x,y=x[mask],y[mask]
    if (np.any(np.ptp(x,axis=0)<np.array(a.shape[::-1])*.15) or
            cv2.contourArea(cv2.convexHull(x.astype(np.float32)))<.015*a.size):
        return None,"concentrated_matches"
    h,w=q.shape[:2];rh,rw=r.shape[:2]
    # Whole-query support and broad smoothed agreement; no fit from ROI truth.
    aligned=cv2.warpAffine(r,M,(w,h),flags=cv2.WARP_INVERSE_MAP|cv2.INTER_LINEAR)
    valid=cv2.warpAffine(np.ones((rh,rw),np.uint8),M,(w,h),flags=cv2.WARP_INVERSE_MAP|cv2.INTER_NEAREST)
    valid=cv2.erode(valid,np.ones((9,9),np.uint8),borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool)
    if valid.sum()<.96*(h-8)*(w-8):return None,"insufficient_overlap"
    err=cv2.absdiff(cv2.GaussianBlur(q,(5,5),1),cv2.GaussianBlur(aligned,(5,5),1)).mean(2)
    if err[valid].mean()>14:return None,"broad_pixel_disagreement"
    for yy in np.array_split(np.arange(h),4):
        for xx in np.array_split(np.arange(w),4):
            sel=np.ix_(yy,xx); vm=valid[sel]
            if vm.any() and err[sel][vm].mean()>28:return None,"cell_pixel_disagreement"
    dup=duplicates(q,r)
    if dup is not False:return None,"duplicate_or_unresolved_exact_candidates"
    residual=np.linalg.norm(x@M[:,:2].T+M[:,2]-y,axis=1)
    return (M,float(residual.max())),None
def norm(M,qshape,rshape):
    h,w=qshape;rh,rw=rshape
    E=M.copy();E[:,2]+=.5-M[:,:2]@np.array([.5,.5])
    n=np.column_stack((np.diag([1/rw,1/rh])@E[:,:2]@np.diag([w,h]),E[:,2]/[rw,rh]))
    return n.tolist()
def independent_roi(q,r,fit,region,data):
    if fit is None or data is None:return {"status":"abstain","reason":"no_supported_independent_fit"}
    M,guard=fit;h,w=q.shape[:2];rh,rw=r.shape[:2]
    E=M.copy(); E[:,2]+=.5-M[:,:2]@np.array([.5,.5])
    l,t,v,b=np.asarray(region)*[rw,rh,rw,rh]
    corners=np.array([[l,t],[v,t],[v,b],[l,b]])
    target=(corners-E[:,2])@np.linalg.inv(E[:,:2]).T
    border=max(1.,guard)/np.linalg.svd(M[:,:2],compute_uv=False).min()
    if np.any(target.min(0)<border) or np.any(target.max(0)>[w-border,h-border]):
        return {"status":"abstain","reason":"not_guarded_full_coverage"}
    return summarize(mask_center(norm(M,q.shape[:2],r.shape[:2]),region,q.shape[:2]),data)
def truth_corner_error(n,record):
    if record["literal_edge_matrix"] is None:return None
    w,h=record["query_size"];rw,rh=record["reference_size"]
    c=np.array([[0,0],[1,0],[1,1],[0,1]],float)
    a=(c@np.array(n)[:,:2].T+np.array(n)[:,2])*[rw,rh]
    E=np.asarray(record["literal_edge_matrix"])
    b=(c*[w,h])@E[:,:2].T+E[:,2]
    return round(float(np.linalg.norm(a-b,axis=1).max()),6)
def global_intersects(comparison,box):
    if comparison["status"]!="compared":return None
    # Whole-query boxes are enclosures, not exact masks: conservative
    # positive overlap in master normalized coordinates, including false
    # inclusion from a region whose box spans the ROI without evidence inside.
    l,t,r,b=box
    shape=np.array([[l,t],[r,t],[r,b],[l,b]],np.float32)
    return any(cv2.intersectConvexConvex(shape,np.asarray(i["reference_quad"],np.float32))[0]>0
               for i in comparison["regions"])
manifest=json.loads((HERE/"manifest.json").read_text())
assert manifest["source_manifest_sha256"]==digest(HERE/"sources.json")
assert manifest["freeze_script_sha256"]==digest(HERE/"freeze.py")
records=[];times=defaultdict(list)
for pair in manifest["pairs"]:
    qp,rp=ASSETS/pair["query"],ASSETS/pair["reference"]
    assert digest(qp)==pair["query_sha256"] and digest(rp)==pair["reference_sha256"]
    s=time.monotonic()
    try: comp=compare_images(qp,rp)
    except ValueError as e: comp={"status":"abstain","reason":str(e),"location":{"status":"abstain","reason":"decode_refusal"}}
    times["existing_public_compare"].append(time.monotonic()-s)
    loc=comp["location"]
    if comp["status"]=="compared":
        wcq,wcr=_load_working_image(qp),_load_working_image(rp)
        q,r=wcq.rgb,wcr.rgb
        from blindsight.image_changes import _working_matrix
        data=residual(q,r,_working_matrix(loc,q.shape[:2],r.shape[:2]))
    else:q=r=data=None
    qr,rr=read_rgb(qp),read_rgb(rp)
    s=time.monotonic();fit,reason=independently_fit(qr,rr);times["independent_fit_native"].append(time.monotonic()-s)
    idata=residual(qr,rr,fit[0]) if fit is not None else None
    results=[]
    for roi in pair["rois"]:
        box=(np.asarray(roi["box"],np.float64)/np.asarray(pair["reference_size"]*2,np.float64)).tolist()
        s=time.monotonic()
        result,mp,_=recipe(q,r,comp,box,data)
        times["roi_recipe_after_fit_and_residual"].append(time.monotonic()-s)
        if comp["status"]=="compared":
            s=time.monotonic()
            correct,enclosing=manual_same_fit(q,comp,box,data)
            times["manual_polygon_and_box_after_fit_and_residual"].append(time.monotonic()-s)
        else:correct=enclosing=None
        independently=independent_roi(qr,rr,fit,box,idata)
        results.append({**roi,"global_box_intersection":global_intersects(comp,box),"recipe":result,
                        "manual_polygon":correct,"manual_enclosing_box":enclosing,"independent_fit":independently})
    records.append(dict(id=pair["id"],source=pair["source"],kind=pair["kind"],
      existing_status=comp["status"],reason=comp.get("reason"),location_reason=loc.get("reason"),
      region_count=comp.get("region_count"),fit_maximum_corner_error_px=truth_corner_error(loc["query_to_reference"],pair) if loc["status"]=="mapped" else None,
      existing_normalized_matrix=loc.get("query_to_reference"),independent_fit_reason=reason,
      independent_fit_corner_error_px=truth_corner_error(norm(fit[0],qr.shape[:2],rr.shape[:2]),pair) if fit is not None else None,
      independent_center_matrix=fit[0].tolist() if fit is not None else None,results=results))
    print(pair["id"],pair["kind"],comp["status"],[(x["recipe"].get("study_alarm"),x["independent_fit"].get("study_alarm")) for x in results],flush=True)
write(OUT/"results.json",records)
summary={}
for kind in sorted({r["expected"] for p in records for r in p["results"]}):
    rows=[r for p in records for r in p["results"] if r["expected"]==kind]
    summary[kind]={"n":len(rows),"global_yes":sum(r["global_box_intersection"] is True for r in rows),
        "global_no":sum(r["global_box_intersection"] is False for r in rows),"global_abstain":sum(r["global_box_intersection"] is None for r in rows)}
    for arm in ("recipe","manual_polygon","manual_enclosing_box","independent_fit"):
        summary[kind][arm]={"alarm":sum(r[arm] is not None and r[arm].get("study_alarm") is True for r in rows),
          "no_alarm":sum(r[arm] is not None and r[arm].get("study_alarm") is False for r in rows),
          "abstain":sum(r[arm] is None or r[arm]["status"]=="abstain" for r in rows)}
write(OUT/"summary.json",summary)
write(OUT/"timings.json",{"seconds_median":{k:median(v) for k,v in times.items()},"sample_counts":{k:len(v) for k,v in times.items()}})
print(json.dumps(summary,indent=2))
