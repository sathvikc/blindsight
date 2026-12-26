"""Post-trial literal-box diagnostic only; never used for proposals or tuning."""
import gzip,json,sys,hashlib
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
from methods import gray,edge,directed,unit_gradient,oriented,tile_support,witness
capture,prepared=map(Path,sys.argv[1:3])
freeze=json.loads(gzip.decompress(Path(__file__).with_name("freeze.json.gz").read_bytes()))
cv2.setNumThreads(1)
def load(item):
    p=(capture if item.get("directory")=="capture" else prepared)/item["file"]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==item["sha256"]
    with Image.open(p) as im:return im.convert("RGB")
out=[]
for c in freeze["pairs"]:
    if c["kind"]!="positive":continue
    q=gray(np.asarray(load(c["query"])))
    r=gray(np.asarray(load(c["reference"]).crop(c["expected"])))
    qe,re=edge(q),edge(r)
    uq,ur=unit_gradient(q),unit_gradient(r)
    qo,qh=oriented(qe,re,uq,ur)
    ro,rh=oriented(re,qe,ur,uq)
    out.append({"case":c["id"],"query_edges":int(qe.sum()),"reference_edges":int(re.sum()),
                "query_support":directed(qe,re),"reference_support":directed(re,qe),
                "query_orientation_support":qo,"reference_orientation_support":ro,
                "tile_support":tile_support(qe,re,qh,rh),
                "literal_candidate_pass":witness(q,r,qe,"candidate") is not None,
                "literal_independent_pass":witness(q,r,qe,"gradient") is not None})
print(json.dumps(out,indent=2))
