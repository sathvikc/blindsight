"""Hash complete previous color region, batch and run results at baseline/current source."""
import hashlib,json
from pathlib import Path
from blindsight import measure_color_regions,measure_color_regions_batch,measure_color_runs
f=json.loads(Path("freeze.json").read_text());out={}
for p in f["plans"]:
    path=Path("rasters",p["source"]+".png");meta=f["rasters"][str(path)]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==meta["sha256"]
    w,h=meta["size"];color=p["color"];tol=p["tolerance"]
    full=measure_color_regions(path,color,tolerance=tol)
    crop=[{"color":color,"tolerance":tol,"crop":[(x+.25)/w,(y+.25)/h,(x+.75)/w,(y+.75)/h]}
          for x,y in p["points"]]
    per=[measure_color_regions(path,**q) for q in crop]
    batches=[measure_color_regions_batch(path,crop[i:i+8]) for i in range(0,len(crop),8)]
    assert [x for b in batches for x in b["results"]]==per
    ys=list(dict.fromkeys(y for x,y in p["points"]))
    runs=measure_color_runs(path,color,axis="rows",positions=ys,tolerance=tol)
    payload={"full":full,"per":per,"batches":batches,"runs":runs}
    out[p["id"]]={"sha256":hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
                  "points":len(p["points"])}
print(json.dumps(out,sort_keys=True,indent=2))
