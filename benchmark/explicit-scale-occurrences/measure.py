"""Reproduce the explicit-size composition and independent RGB baseline."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import platform
import sys
import tempfile
from time import perf_counter

import cv2
import numpy as np
import PIL
from PIL import Image

from blindsight import find_occurrences, locate_image

root = Path(sys.argv[1])
destination = Path(sys.argv[2])
freeze = json.loads(Path(__file__).with_name("freeze.json").read_text())
cv2.setNumThreads(1)

def checked(item):
    p = root / item["file"]
    if hashlib.sha256(p.read_bytes()).hexdigest() != item["sha256"]:
        raise ValueError("input changed: " + str(p))
    return p

def rgb(p):
    with Image.open(p) as im:
        return np.asarray(im.convert("RGB"))

def overlap(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])

def independent(qpath, rpath):
    """SQDIFF correlation proposals, independent direct RGB confirmation."""
    q, r = rgb(qpath), rgb(rpath)
    h,w = q.shape[:2]
    rh,rw = r.shape[:2]
    def refusal(reason, count=0):
        return {"status":"abstain","reason":reason,"matches":[],"proposal_count":count}
    if min(w,h)<8 or max(w,h)>256 or max(rw,rh)>4096 or rw*rh>8_000_000:
        return refusal("input_cap")
    if h>rh or w>rw:
        return {"status":"no_match","matches":[],"proposal_count":0}
    d = q.astype(np.int16)
    transitions = sum(np.count_nonzero((np.abs(np.diff(d,axis=ax))>=16).any(axis=2))
                      for ax in (0,1))
    if np.std(q.reshape(-1,3),axis=0).max()<8 or transitions<8:
        return refusal("low_texture")
    score=cv2.matchTemplate(r,q,cv2.TM_SQDIFF_NORMED)
    keep=np.isfinite(score)&(score<=.02)&(score==cv2.erode(score,np.ones((3,3),np.uint8)))
    count=int(np.count_nonzero(keep))
    if count>1024:
        return refusal("proposal_cap",count)
    ys,xs=np.nonzero(keep)
    matches=[]
    for x,y in zip(xs,ys):
        x,y=int(x),int(y)
        error=np.abs(d-r[y:y+h,x:x+w].astype(np.int16))
        mean=float(error.mean())
        changed=float((error.max(axis=2)>35).mean())
        worst=max(float(tile.mean()) for row in np.array_split(error,4,0)
                  for tile in np.array_split(row,4,1))
        if mean>6 or changed>.01 or worst>10:
            continue
        matches.append({"box_pixels":[x,y,x+w,y+h],"mean_rgb_error":mean,
                        "fraction_max_channel_error_gt35":changed,
                        "worst_tile_mean_rgb_error":worst,"sqdiff":float(score[y,x])})
    distinct=[]
    for m in sorted(matches,key=lambda m:(m["mean_rgb_error"],m["sqdiff"],m["box_pixels"][1],m["box_pixels"][0])):
        x,y=m["box_pixels"][:2]
        if any(abs(x-n["box_pixels"][0])<=2 and abs(y-n["box_pixels"][1])<=2 for n in distinct):
            continue
        if any(overlap(m["box_pixels"],n["box_pixels"]) for n in distinct):
            return refusal("ambiguous_overlap",count)
        distinct.append(m)
        if len(distinct)>128:
            return refusal("result_cap",count)
    return {"status":"matches" if distinct else "no_match","matches":distinct,"proposal_count":count}

def combine(parts):
    """An abstention never silently becomes a complete multi-size list."""
    matches=[]
    for n,result in parts:
        if result["status"]=="abstain":
            return {"status":"abstain","reason":f"{n}:{result['reason']}","matches":[]}
        for m in result["matches"]:
            box=m["box_pixels"]
            if any(overlap(box,z["box_pixels"]) for z in matches):
                return {"status":"abstain","reason":"cross_size_overlap","matches":[]}
            matches.append({"size":n,**m})
            if len(matches)>128:
                return {"status":"abstain","reason":"combined_result_cap","matches":[]}
    return {"status":"matches" if matches else "no_match",
            "matches":sorted(matches,key=lambda m:(m["box_pixels"][1],m["box_pixels"][0]))}

def many(templates,rpath,method,query_size,folder):
    parts=[]
    for n,qpath in sorted(templates.items()):
        if method in {"resize_public","resize_sqdiff"} and n!=query_size:
            src=templates[query_size]
            qpath=folder / f"{method}-{n}.png"
            if method=="resize_public":
                with Image.open(src) as im:
                    im.convert("RGB").resize((n,n),Image.Resampling.BILINEAR).save(qpath)
            else:
                q=rgb(src)
                q=cv2.resize(q,(n,n),interpolation=cv2.INTER_AREA if n<query_size else cv2.INTER_LINEAR)
                Image.fromarray(q).save(qpath)
        finder=independent if method.endswith("sqdiff") else find_occurrences
        parts.append((n,finder(qpath,rpath)))
    return {**combine(parts),"per_size":dict(parts)}

def evaluate(case, templates, rpath, query_size):
    truth={tuple(p["box"]) for p in case.get("placements",[]) if p["kind"]=="truth"}
    unsupported={tuple(p["box"]) for p in case.get("placements",[]) if p["kind"]=="unsupported"}
    records=[]
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for method in ("same_scale","strict_locator","resize_public","resize_sqdiff","calibrated_public","calibrated_sqdiff"):
            started=perf_counter()
            if method=="same_scale":
                result=find_occurrences(templates[query_size],rpath)
            elif method=="strict_locator":
                result=locate_image(templates[query_size],rpath)
                # The strict locator has a different geometry contract; only
                # grade an aligned quadrilateral when all four corners are
                # within 0.5px of the expected axis-aligned pixel edges.
                boxes=[]
                if result.get("status")=="mapped":
                    quad=result.get("reference_quad")
                    if quad and len(quad)==4:
                        coords=np.asarray(quad)*np.asarray(result["reference_size"])
                        x0,y0=np.min(coords,axis=0)
                        x1,y1=np.max(coords,axis=0)
                        rounded=np.rint([x0,y0,x1,y1]).astype(int)
                        ideal=np.array([[rounded[0],rounded[1]],[rounded[2],rounded[1]],
                                        [rounded[2],rounded[3]],[rounded[0],rounded[3]]])
                        if np.max(np.abs(coords-ideal))<=.5:
                            boxes=[{"box_pixels":rounded.tolist()}]
                result={"status":result.get("status"),"matches":boxes,"raw":result}
            else:
                result=many(templates,rpath,method,query_size,folder)
            ms=(perf_counter()-started)*1000
            actual={tuple(m["box_pixels"]) for m in result["matches"]}
            correct=actual&truth
            records.append({"case":case["id"],"kind":case["kind"],
                            "format":case.get("format","png"),"source":case.get("source"),
                            "method":method,"milliseconds":ms,"truth":sorted(truth),
                            "correct":sorted(correct),"non_anchor_correct":sum(b[2]-b[0]!=query_size for b in correct),
                            "non_anchor_truth":sum(b[2]-b[0]!=query_size for b in truth),
                            "unmatched":sorted(actual-truth-unsupported),
                            "unsupported_returns":sorted(actual&unsupported),
                            "control_pass":result["status"]=="abstain" if case["kind"]=="control" else None,
                            "result":result})
    return records

print("Python",platform.python_version(),"Pillow",PIL.__version__,"OpenCV",cv2.__version__,"NumPy",np.__version__,flush=True)
sources={s["id"]:s for s in freeze["browser"]["sources"]}
with destination.open("w") as f:
    for case in freeze["browser"]["cases"]+freeze["controls"]:
        if case["kind"]=="control":
            templates={int(n):checked(v) for n,v in case["templates"].items()}
            ref=checked(case["reference"])
            query_size=case["query_size"]
        else:
            templates={int(n):checked(v) for n,v in sources[case["source"]]["templates"].items()}
            ref=checked({"file":case["reference"],"sha256":case["sha256"]})
            query_size=72
        for record in evaluate(case,templates,ref,query_size):
            f.write(json.dumps(record,separators=(",",":"))+"\n")
        f.flush()
        print(case["id"],flush=True)
