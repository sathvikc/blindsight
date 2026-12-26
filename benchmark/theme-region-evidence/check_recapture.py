"""Compare exact capture receipts and quantify any pixel drift without regrading."""
from pathlib import Path
import hashlib,json,sys
from PIL import Image
import numpy as np
a,b=map(Path,sys.argv[1:3])
x=json.loads((a/"capture.json").read_text());y=json.loads((b/"capture.json").read_text())
assert {k:x[k] for k in x if k!="cases"}=={k:y[k] for k in y if k!="cases"}
assert len(x["cases"])==len(y["cases"])
diff=[]
for c,d in zip(x["cases"],y["cases"]):
    assert c["file"]==d["file"]
    assert hashlib.sha256((a/c["file"]).read_bytes()).hexdigest()==c["sha256"]
    assert hashlib.sha256((b/d["file"]).read_bytes()).hexdigest()==d["sha256"]
    assert c["geometry"]==d["geometry"]
    if c["sha256"]==d["sha256"]:continue
    with Image.open(a/c["file"]) as i,Image.open(b/d["file"]) as j:
        delta=np.abs(np.asarray(i.convert("RGB")).astype(np.int16)-np.asarray(j.convert("RGB")).astype(np.int16))
    changed=delta.max(axis=2)>0
    x0,y0,x1,y1=c["geometry"]["box"]
    coords=np.nonzero(changed)
    diff.append({"case":c["file"],"original_sha256":c["sha256"],"repeat_sha256":d["sha256"],
                 "changed_pixels":int(changed.sum()),"total_pixels":int(changed.size),
                 "target_changed_pixels":int(changed[y0:y1,x0:x1].sum()),
                 "maximum_channel_delta":int(delta.max()),"mean_rgb_error":float(delta.mean()),
                 "changed_inclusive_extent":[int(coords[1].min()),int(coords[0].min()),int(coords[1].max()),int(coords[0].max())] if coords[0].size else None})
print(json.dumps({"captured":len(x["cases"]),"exact_raster_hashes":len(x["cases"])-len(diff),
                  "all_DOM_and_metadata_equal":True,"changed":diff},indent=2))
