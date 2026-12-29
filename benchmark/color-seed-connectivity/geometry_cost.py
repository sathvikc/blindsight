"""Read-only measurement of selected-region geometry algorithms on frozen and bounded stress masks."""
import hashlib,json,time,statistics
from pathlib import Path
import cv2,numpy as np
from blindsight import color_regions as native

cv2.setNumThreads(1)
f=json.loads(Path("freeze.json").read_text())
o=json.loads(Path("oracle.json").read_text())
def per_group(labels,ids):
    result=[];scratch=np.empty(labels.shape,np.uint8)
    for lbl,g in ids.items():
        cv2.compare(labels,lbl,cv2.CMP_EQ,dst=scratch)
        x,y,w,h=cv2.boundingRect(scratch)
        result.append({"group":g,"matched_pixels":cv2.countNonZero(scratch),"box_pixels":[x,y,x+w,y+h]})
    return result
def slabs(labels,ids):
    h,w=labels.shape;n=len(ids)
    if not n:return []
    counts=np.bincount(labels.ravel());lut=np.zeros(counts.size,np.int32)
    for label,g in ids.items():lut[label]=g
    left=np.full(n,w,np.int32);right=np.zeros(n,np.int32);top=np.full(n,h,np.int32);bottom=np.zeros(n,np.int32)
    for y0 in range(0,h,128):
        slab=lut[labels[y0:y0+128]];yy,xx=np.nonzero(slab);idx=slab[yy,xx]-1
        np.minimum.at(left,idx,xx);np.maximum.at(right,idx,xx+1)
        np.minimum.at(top,idx,yy+y0);np.maximum.at(bottom,idx,yy+y0+1)
    return [{"group":g,"matched_pixels":int(counts[l]),"box_pixels":[int(x[g-1]) for x in (left,top,right,bottom)]} for l,g in ids.items()]
def check(mask,points,expected=None):
    n,labels=cv2.connectedComponentsWithAlgorithm(mask,8,cv2.CV_32S,cv2.CCL_SAUF)
    ids={}
    for x,y in points:
        lab=int(labels[y,x])
        if lab and lab not in ids:ids[lab]=len(ids)+1
    a=slabs(labels,ids);b=per_group(labels,ids)
    assert a==b and (expected is None or expected==a)
    times={"slab":[],"per_group":[]}
    for i in range(5):
        methods=[("slab",slabs),("per_group",per_group)]
        for name,fn in methods[i%2:]+methods[:i%2]:
            t=time.perf_counter_ns();fn(labels,ids);times[name].append((time.perf_counter_ns()-t)/1e6)
    return {"total_components":n-1,"selected_groups":len(ids),"shape":list(mask.shape),"times_ms":times,"median_ms":{k:statistics.median(v) for k,v in times.items()}}
out={}
for p in f["plans"]:
    if p["id"] not in ("maze-gray","mtr-purple","trace-1","land-white","land-black","mask-brown","mask-gray"):continue
    file=Path("rasters",p["source"]+".png")
    _,rgb,reason,_=native._load_native_rgb(file);assert not reason
    mask=native._color_mask(rgb,tuple(bytes.fromhex(p["color"][1:])),p["tolerance"])
    out[p["id"]]=check(mask,p["points"],o["plans"][p["id"]]["groups"])
# near maximal source area, one dense component, 32 long components, and ~1M isolated dots
H,W=976,4096
mask=np.full((H,W),255,np.uint8);out["dense-large"]=check(mask,[[0,0],[W-1,H-1]])
mask[:,1::2]=0;out["stripes-large"]=check(mask,[[i*2,0] for i in range(32)])
mask[1::2,:]=0;out["dots-large"]=check(mask,[[i*2,0] for i in range(32)])
for name,r in out.items():print(name,r["selected_groups"],r["total_components"],r["median_ms"])
Path("geometry-cost.json").write_text(json.dumps(out,indent=2)+"\n")
