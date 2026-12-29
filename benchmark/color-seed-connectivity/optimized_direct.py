"""Separate timing check with optimized OpenCV mask+all-component statistics, not a new score."""
import hashlib,json,time,statistics
from pathlib import Path
import numpy as np,cv2
from PIL import Image
from blindsight import measure_color_connectivity
cv2.setNumThreads(1)
f=json.loads(Path("freeze.json").read_text());expected=json.loads(Path("product-results.json").read_text())
out={}
def direct(p):
    with Image.open(Path("rasters",p["source"]+".png")) as im:rgb=np.asarray(im.convert("RGB"))
    t=p["tolerance"];c=tuple(bytes.fromhex(p["color"][1:]))
    mask=cv2.inRange(rgb,tuple(max(0,v-t) for v in c),tuple(min(255,v+t) for v in c))
    _,labels,stats,_=cv2.connectedComponentsWithStatsWithAlgorithm(mask,8,cv2.CV_32S,cv2.CCL_GRANA)
    ids={};seeds=[]
    for pt in p["points"]:
        x,y=pt;l=int(labels[y,x]);gid=None
        if l:gid=ids.setdefault(l,len(ids)+1)
        seeds.append({"point":pt,"matches_color":bool(l),"group":gid})
    groups=[]
    for label,g in ids.items():
        x,y,w,h,count=map(int,stats[label]);groups.append({"group":g,"matched_pixels":count,"box_pixels":[x,y,x+w,y+h]})
    return {"seeds":seeds,"groups":groups}
def product(p):
    return measure_color_connectivity(Path("rasters",p["source"]+".png"),p["color"],points=p["points"],tolerance=p["tolerance"])
for p in f["plans"]:
    if p["id"] not in ("maze-gray","mtr-purple","trace-1","land-white","mask-brown"):continue
    assert direct(p)=={k:expected[p["id"]]["candidate"][k] for k in ("seeds","groups")}
    methods={"direct_A1":direct,"direct_A2":direct,"product":product};d={k:[] for k in methods};order=tuple(methods)
    for fn in methods.values():fn(p)
    for i in range(7):
        for k in order[i%3:]+order[:i%3]:
            t=time.perf_counter_ns();methods[k](p);d[k].append((time.perf_counter_ns()-t)/1e6)
    out[p["id"]]={"exact":True,"rounds_ms":d,"median_ms":{k:statistics.median(v) for k,v in d.items()}}
    print(p["id"],out[p["id"]]["median_ms"])
Path("optimized-direct-results.json").write_text(json.dumps(out,indent=2)+"\n")
