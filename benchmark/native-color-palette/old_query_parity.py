"""Hash complete previous descriptors and color result dictionaries, not timing or version."""
from pathlib import Path
import hashlib,json
from blindsight import extract,measure_color_regions,measure_color_regions_batch,measure_color_runs,measure_color_connectivity
from blindsight.crop_extraction import SourceError
f=json.loads(Path("freeze.json").read_text());out={}
def digest(r):return hashlib.sha256(json.dumps(r,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
for p in f["plans"]:
    path=Path("rasters",p["source"]+".png").resolve();meta=f["rasters"]["rasters/"+path.name]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==meta["sha256"]
    w,h=meta["size"];x,y,X,Y=p["box"];crop=[x/w,y/h,X/w,Y/h]
    try:
        descriptor=extract(str(path),modules=["stats","colors","regions","indexed_color"],crop=crop).to_json()
    except (ValueError,SourceError) as exc:descriptor={"error":str(exc)}
    colors=p["targets"][:2] or ["#ffffff","#000000"]
    qs=[{"color":c,"crop":crop} for c in colors]
    regions=[measure_color_regions(path,**q) for q in qs]
    batches=measure_color_regions_batch(path,qs)
    assert batches["results"]==regions
    runs=measure_color_runs(path,colors[0],axis="rows",positions=[y,Y-1,y],span=[x,X])
    groups=measure_color_connectivity(path,colors[0],points=[[x,y],[X-1,Y-1],[x,y]])
    payload={"descriptor":descriptor,"regions":regions,"batch":batches,"runs":runs,"connectivity":groups}
    out[p["id"]]={"sha256":digest(payload)}
# Representative ordinary default descriptors too, with fixed source labels.
for name in ["bootstrap-solid","pico-outline","stacked","swatches"]:
    path=Path("rasters",name+".png").resolve()
    out["default-"+name]={"sha256":digest(extract(str(path)).to_json())}
print(json.dumps(out,sort_keys=True,indent=2))
