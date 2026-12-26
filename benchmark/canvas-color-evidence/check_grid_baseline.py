"""Supplementary strongest existing-output union; does not change original scores."""
import json,sys
from pathlib import Path
import numpy as np
from blindsight import extract

root,out=map(Path,sys.argv[1:3])
f=json.loads(Path(__file__).with_name("freeze.json").read_text())
rows=[]
for r in f["cases"]:
    d=extract(str(root/r["file"]),modules=["colors","regions"])
    color=d.get("colors").data
    swatches=color["dominant"]+color["accent"]+[c for row in color["grid"] for c in row]+[v for v in d.get("regions").data["regions"] if not v["background"]]
    cols=[np.array([int(s["hex"][i:i+2],16) for i in (1,3,5)]) for s in swatches]
    hits=[any(np.max(np.abs(c-np.array(t["rgb"])))<=32 for c in cols) for t in r["palette_targets"]]
    rows.append({"id":r["id"],"hits":sum(hits),"targets":len(hits),"hit_flags":hits})
out.write_text(json.dumps({"scope":"post-measurement stronger existing baseline; original thresholds and candidate results unchanged","rows":rows},indent=2)+"\n")
