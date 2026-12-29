"""Compare the same optimized packed RGB histogram on a direct opaque decoder path."""
import json,time,statistics
from pathlib import Path
from PIL import Image
import numpy as np,cv2
# Load definitions without executing scoring; use the exact same histogram kernel for comparison.
exec(compile(Path("measure.py").read_text().split("out={};cache={}",1)[0],"measure.py","exec"))
out={}
def local(p):
    with Image.open(file(p)) as im:rgb=np.asarray(im.convert("RGB"))
    x,y,X,Y=p["box"];return histogram_numpy(rgb[y:Y,x:X],p["limit"])
for p in f["plans"]:
    if p["id"] not in ("bootstrap-solid-row","pico-outline-row","stacked-legend","swatches-top32","photo","dither"):continue
    a=local(p);b=prototype(p);assert a=={k:b[k] for k in a}
    methods={"direct_A1":local,"direct_A2":local,"native_prototype":prototype};times={n:[] for n in methods};order=tuple(methods)
    for i in range(7):
        for k in order[i%3:]+order[:i%3]:
            t=time.perf_counter_ns();methods[k](p);times[k].append((time.perf_counter_ns()-t)/1e6)
    out[p["id"]]={"same":True,"rounds_ms":times,"median_ms":{k:statistics.median(v) for k,v in times.items()}}
    print(p["id"],out[p["id"]]["median_ms"])
Path("optimized-direct-results.json").write_text(json.dumps(out,indent=2)+"\n")
