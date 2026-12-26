"""Run frozen paired evaluation with all raw proposed/accepted evidence."""
from __future__ import annotations
import gzip
import hashlib
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
import cv2
import numpy as np
import PIL
from PIL import Image
from blindsight import find_occurrences,locate_image,compare_images
from methods import search

captured,prepared,result=map(Path,sys.argv[1:4])
freeze=json.loads(gzip.decompress(Path(__file__).with_name("freeze.json.gz").read_bytes()))
cv2.setNumThreads(1)
def check(item):
    root=captured if item.get("directory")=="capture" else prepared
    p=root/item["file"]
    if hashlib.sha256(p.read_bytes()).hexdigest()!=item["sha256"]:raise ValueError("frozen input bytes changed "+str(p))
    return p
def image(p):
    with Image.open(p) as im:return np.asarray(im.convert("RGB"))
def quad_box(obj):
    if obj.get("status")!="mapped":return None,None
    coords=np.asarray(obj["reference_quad"])*np.asarray(obj["reference_size"])
    x0,y0=np.min(coords,axis=0);x1,y1=np.max(coords,axis=0)
    ext=np.array([x0,y0,x1,y1])
    ideal=np.array([[x0,y0],[x1,y0],[x1,y1],[x0,y1]])
    if np.max(np.abs(coords-ideal))>1:
        return None,coords.tolist()
    return ext.tolist(),coords.tolist()
def matches(out,method):
    if method=="locate":
        b,q=quad_box(out);return [b] if b is not None else [],q
    if method=="compare":
        b,q=quad_box(out.get("location",{}));return [b] if b is not None else [],q
    return [m["box_pixels"] for m in out["matches"]],None
def correct(boxes,expect):
    return [b for b in boxes if expect is not None and max(abs(float(x)-y) for x,y in zip(b,expect))<=1]
print("Python",platform.python_version(),"OpenCV",cv2.__version__,"Pillow",PIL.__version__,"NumPy",np.__version__,flush=True)
with result.open("w") as f:
    for case in freeze["pairs"]:
        qp,rp=check(case["query"]),check(case["reference"])
        for name in ("same_scale","locate","compare","gray","canny","gradient","candidate"):
            t=perf_counter()
            try:
                if name=="same_scale":out=find_occurrences(qp,rp)
                elif name=="locate":out=locate_image(qp,rp)
                elif name=="compare":out=compare_images(qp,rp)
                else:out=search(image(qp),image(rp),name)
            except (ValueError,RuntimeError) as e:
                # Preserve concrete failures; an exception is not successful abstention.
                out={"status":"error","reason":str(e),"matches":[]}
            elapsed=perf_counter()-t
            boxes,quad=matches(out,name)
            good=correct(boxes,case["expected"])
            verdict=("correct" if len(good)==1 and len(boxes)==1 else "wrong_box" if boxes else "abstain")
            if case["kind"] in {"negative","ambiguous"}:
                verdict="accepted_control" if boxes else "refused_control"
            elif case["kind"]=="out_of_scope":verdict="out_of_scope_return" if boxes else "out_of_scope_refusal"
            if out["status"]=="error":verdict="error"
            record={"case":case["id"],"source":case["source"],"kind":case["kind"],"variant":case["variant"],
                    "method":name,"elapsed_ms":1000*elapsed,"expected":case["expected"],"boxes":boxes,"quad":quad,
                    "verdict":verdict,"result":out}
            f.write(json.dumps(record,separators=(",",":"))+"\n")
        f.flush()
        print(case["id"],flush=True)
