"""Summarize measured membership and independently decoded intervention deltas."""
from __future__ import annotations
import json
from pathlib import Path
import sys
import cv2
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
ASSETS,RESULTS,OUT=map(Path,sys.argv[1:4])
manifest=json.loads((HERE/"manifest.json").read_text())
records=json.loads(RESULTS.read_text())
assert [p["id"] for p in records]==[p["id"] for p in manifest["pairs"]]
def rgb(path):
    with Image.open(path) as im:return np.asarray(im.convert("RGB")).copy()
def raw_mask(E,shape,box):
    y,x=np.ogrid[:shape[0],:shape[1]]
    X=E[0,0]*(x+.5)+E[0,1]*(y+.5)+E[0,2]
    Y=E[1,0]*(x+.5)+E[1,1]*(y+.5)+E[1,2]
    l,t,r,b=box
    return (X>=l)&(X<r)&(Y>=t)&(Y<b)
data=[]
for p,r in zip(manifest["pairs"],records):
    if p["intervention_query_box"] is None:continue
    assert len(p["rois"])==1
    roi=p["rois"][0];q=rgb(ASSETS/p["query"])
    E=np.array(p["literal_edge_matrix"],np.float64)
    base=p["query"].split("-")[0]
    if p["kind"] in ("opaque_12x12","tiny_4x4"):
        original=rgb(ASSETS/(base+"-0.png"))
    elif p["kind"]=="rotated_opaque_jpeg80":
        original=rgb(ASSETS/(base+"-3.jpg"))
    else:
        M=E.copy();M[:,2]+=-.5+M[:,:2]@np.array([.5,.5])
        original=cv2.warpAffine(rgb(ASSETS/p["reference"]),M,tuple(p["query_size"]),flags=cv2.WARP_INVERSE_MAP|cv2.INTER_LINEAR)
    changed=np.any(q!=original,axis=2)
    area=raw_mask(E,q.shape[:2],roi["box"])
    result=r["results"][0]
    data.append({"id":p["id"],"source":p["source"],"kind":p["kind"],
        "actual_decoded_different_query_centers":int(changed.sum()),"literal_roi_different_centers":int((changed&area).sum()),
        "literal_roi_centers":int(area.sum()),
        "fitted_roi_centers":result["recipe"].get("roi_centers"),
        "manual_enclosing_roi_centers":(result["manual_enclosing_box"] or {}).get("roi_centers")})
rows=[r for p in records for r in p["results"] if r["recipe"]["status"]=="measured"]
out={"measured_rois":len(rows),"exact_same_fit_manual_payloads":sum(r["recipe"]==r["manual_polygon"] for r in rows),
     "existing_max_corner_error_px":max(p["fit_maximum_corner_error_px"] for p in records if p["fit_maximum_corner_error_px"] is not None),
     "independent_max_corner_error_px":max(p["independent_fit_corner_error_px"] for p in records if p["independent_fit_corner_error_px"] is not None),
     "interventions":data}
OUT.write_text(json.dumps(out,indent=2)+"\n")
