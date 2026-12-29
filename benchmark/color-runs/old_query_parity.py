"""Replay unchanged public regional and batch outputs under baseline/current code."""
import hashlib
import json
from pathlib import Path
from blindsight import measure_color_regions, measure_color_regions_batch

freeze = json.loads(Path("freeze.json").read_text())
tol = json.loads(Path("tolerance-freeze.json").read_text())
out={}
for plan in freeze["plans"]+tol["plans"]:
    path = Path("rasters",plan["source"]+".png")
    w,h = freeze["rasters"][str(path)]["size"]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==freeze["rasters"][str(path)]["sha256"]
    st,en=plan["span"]
    qs=[]
    for i in plan["positions"]:
        bounds= [i,st,i+1,en] if plan["axis"]=="columns" else [st,i,en,i+1]
        box=[v/d for v,d in zip(bounds,[w,h,w,h])]
        qs.append({"color":plan["color"],"tolerance":plan["tolerance"],"crop":box})
    per_strip=[measure_color_regions(path,**q) for q in qs]
    batches=[measure_color_regions_batch(path, qs[i:i+8]) for i in range(0,len(qs),8)]
    assert [r for batch in batches for r in batch["results"]]==per_strip
    full=measure_color_regions(path,plan["color"],tolerance=plan["tolerance"])
    witness={"batches":batches,"per_strip":per_strip,"full":full}
    out[plan["id"]]={"sha256":hashlib.sha256(json.dumps(witness,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
                      "strips":len(qs)}
print(json.dumps(out,sort_keys=True,indent=2))
