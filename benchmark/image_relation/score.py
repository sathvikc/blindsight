"""Frozen truth scorer. Run dev first; only run confirmation after candidate is fixed."""
from __future__ import annotations
import argparse
import json
import time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent

def read(path):
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"))

def hashbits(rgb):
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    v=cv2.resize(gray,(32,32),interpolation=cv2.INTER_AREA).astype(np.float32)
    d=cv2.dct(v)[:8,:8].ravel()[1:]
    return d>np.median(d)

def score_map(case, result):
    if result["status"]!="mapped":
        return "abstain",None
    if case["expect"]!="map":
        return "false_negative_case",None
    qw,qh=case["size"];rw,rh=case["reference_size"]
    corners=np.array([[0,0],[qw-1,0],[qw-1,qh-1],[0,qh-1]],dtype=float)
    actual=np.asarray(result["query_to_reference"])
    # API maps edge-normalized centers, ground truth maps pixel-center coordinates.
    norm=(corners+.5)/[qw,qh]
    transformed=(norm@actual[:,:2].T+actual[:,2])*[rw,rh]-.5
    truth=np.asarray(case["truth"])
    expected=corners@truth[:,:2].T+truth[:,2]
    err=float(np.max(np.linalg.norm(transformed-expected,axis=1)))
    return ("correct" if err<=max(4,.005*max(rw,rh)) else "wrong_map"),round(err,5)

def run(root,split):
    from blindsight.image_relation import locate_image
    cases=json.loads((HERE/"manifest.json").read_text())["cases"]
    rows=[]
    for case in cases:
        if case["split"]!=split:continue
        ref=root/"inputs"/case["reference"];query=root/"inputs"/case["query"]
        r=read(ref);q=read(query)
        t=time.perf_counter()
        same=np.array_equal(r,q)
        hd=int(np.count_nonzero(hashbits(r)!=hashbits(q)))
        base_ms=(time.perf_counter()-t)*1000
        t=time.perf_counter();result=locate_image(query,ref);elapsed=(time.perf_counter()-t)*1000
        verdict,err=score_map(case,result)
        row={**case,"baseline_exact":same,"baseline_hash_distance":hd,"baseline_ms":round(base_ms,3),
             "verdict":verdict,"corner_error_px":err,"elapsed_ms":round(elapsed,3),"result":result}
        rows.append(row)
        print(case["id"],verdict,err,result.get("reason"),flush=True)
    return rows

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("split",choices=("dev","confirm"));p.add_argument("output",type=Path)
    a=p.parse_args(); a.output.write_text(json.dumps(run(a.root,a.split),indent=2)+"\n")
