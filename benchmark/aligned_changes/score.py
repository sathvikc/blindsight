"""Score frozen cases and the naive registered-residual control."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time
from collections import defaultdict

import cv2
import numpy as np

from blindsight import locate_image
from blindsight.context import load_context

HERE = Path(__file__).resolve().parent


def geometry(location, case):
    if location["status"]!="mapped":
        return False,None
    if case["truth"] is None:
        return False,None
    qw,qh=case["query_size"]; rw,rh=case["reference_size"]
    xy=np.array([[0,0],[qw-1,0],[qw-1,qh-1],[0,qh-1]],float)
    N=np.asarray(location["query_to_reference"]); M=np.asarray(case["truth"])
    got=(((xy+.5)/[qw,qh])@N[:,:2].T+N[:,2])*[rw,rh]-.5
    truth=xy@M[:,:2].T+M[:,2]
    err=float(np.linalg.norm(got-truth,axis=1).max())
    return err<=max(4,.005*max(rw,rh)),round(err,5)


def naive(query, reference, location):
    if location["status"]!="mapped": return []
    q=load_context(str(query),max_side=1200)
    q.pil.close()
    r=load_context(str(reference),max_side=1200)
    r.pil.close()
    h,w=q.gray.shape; rh,rw=r.gray.shape
    N=np.asarray(location["query_to_reference"])
    A=np.diag([rw,rh])@N[:,:2]@np.diag([1/w,1/h])
    t=N[:,2]*[rw,rh]-.5+A@[.5,.5]
    M=np.column_stack((A,t))
    a=cv2.warpAffine(r.rgb,M,(w,h),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
    valid=cv2.warpAffine(np.ones((rh,rw),np.uint8),M,(w,h),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP)
    valid=cv2.erode(valid,np.ones((5,5),np.uint8),borderType=cv2.BORDER_CONSTANT,borderValue=0)>0
    mask=((np.abs(q.rgb.astype(np.int16)-a.astype(np.int16)).mean(axis=2)>12)&valid).astype(np.uint8)
    _,_,stats,_=cv2.connectedComponentsWithStats(mask,connectivity=8)
    return [[x/w,y/h,(x+ww)/w,(y+hh)/h] for x,y,ww,hh,area in stats[1:] if area>=max(40,.0006*w*h)]


def iou(a,b):
    x0=max(a[0],b[0]); y0=max(a[1],b[1]);x1=min(a[2],b[2]);y1=min(a[3],b[3])
    intersect=max(0,x1-x0)*max(0,y1-y0)
    union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersect
    return intersect/union if union>0 else 0


def region_score(predicted,case):
    w,h=case["query_size"]
    truth=[[x0/w,y0/h,x1/w,y1/h] for x0,y0,x1,y1 in case["boxes"]]
    scores=sorted(((iou(p,t),i,j) for i,p in enumerate(predicted) for j,t in enumerate(truth)),reverse=True)
    used_pred=set();used_truth=set();matched=[]
    for score,i,j in scores:
        if score<.35: break
        if i in used_pred or j in used_truth: continue
        used_pred.add(i);used_truth.add(j)
        matched.append({"prediction":i,"truth":j,"iou":round(score,5)})
    return {"matched":matched,"missed":len(truth)-len(matched),"extra":len(predicted)-len(matched),
            "complete":len(truth)==len(matched)==len(predicted)}


def group(row):
    if row["family"].startswith("public-photo"):return "photo"
    if row["family"].startswith("public-"):return "chart_or_diagram"
    return row["family"]


def summarize(rows):
    out={}
    grouped=defaultdict(list)
    for row in rows:
        for key in dict.fromkeys((row["kind"],row["kind"]+"/"+group(row),row["kind"]+"/"+row["variant"],"all")):
            grouped[key].append(row)
    for k,rr in grouped.items():
        out[k]={"cases":len(rr),"located":sum(r["correct_location"] for r in rr),
                "compared":sum(r["candidate"]["status"]=="compared" for r in rr),
                "strict_located":sum(r.get("strict_correct_location",r["correct_location"]) for r in rr),
                "wrong_or_unmatched_compared":sum(r["candidate"]["status"]=="compared" and not r["correct_location"] for r in rr),
                "candidate_complete":sum(r["correct_location"] and r["candidate"]["status"]=="compared" and r["candidate_score"]["complete"] for r in rr),
                "naive_complete":sum(r["correct_location"] and r["naive_score"]["complete"] for r in rr),
                "matched":sum(len(r["candidate_score"]["matched"]) for r in rr),
                "missed":sum(r["candidate_score"]["missed"] for r in rr),
                "extra":sum(r["candidate_score"]["extra"] for r in rr)}
    return out


def run(root,split):
    from blindsight.image_changes import compare_images
    cases=json.loads((HERE/"manifest.json").read_text())["cases"]
    rows=[]
    for case in cases:
        if case["split"]!=split:continue
        q=root/"inputs"/case["query"];r=root/"inputs"/case["reference"]
        started=time.perf_counter()
        candidate=compare_images(q,r)
        elapsed=time.perf_counter()-started
        location=candidate["location"]
        strict=locate_image(q,r)
        strict_correct,strict_error=geometry(strict,case)
        correct,error=geometry(location,case)
        nb=naive(q,r,location)
        pb=[x["query_bbox"] for x in candidate.get("regions",[])]
        rows.append({**case,"correct_location":correct,"max_corner_error":error,
                     "strict_location":strict,"strict_correct_location":strict_correct,"strict_max_corner_error":strict_error,
                     "candidate":candidate,"candidate_score":region_score(pb,case),
                     "naive_boxes":nb,"naive_score":region_score(nb,case),
                     "elapsed_ms":round(elapsed*1000,3)})
    return {"split":split,"summary":summarize(rows),"rows":rows}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("split",choices=("dev","confirm"));p.add_argument("out",type=Path)
    a=p.parse_args();res=run(a.root,a.split);a.out.write_text(json.dumps(res,indent=2)+"\n")
    print(json.dumps(res["summary"],indent=2))
