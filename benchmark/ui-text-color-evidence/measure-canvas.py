"""Local-only canvas addendum; known draw values, not inferred semantics."""
import json,hashlib
from pathlib import Path
from PIL import Image
import numpy as np
from blindsight import measure_color_regions
m=json.load(open("canvas-addendum-freeze.json"))
assert hashlib.sha256(Path("canvas-addendum-freeze.json").read_bytes()).hexdigest()=="a2f5309a08656e2b60b116d27d4602f322fe9fb796155b0be484c0458948842a"
b=m["truth"]["box"];q=[b[0]/1000,b[1]/800,b[2]/1000,b[3]/800]
assert hashlib.sha256(Path("canvas-addendum.png").read_bytes()).hexdigest()==m["visible_sha256"]
assert hashlib.sha256(Path("canvas-addendum-hidden.png").read_bytes()).hexdigest()==m["hidden_sha256"]
v=np.array(Image.open("canvas-addendum.png").convert("RGB").crop(b))
h=np.array(Image.open("canvas-addendum-hidden.png").convert("RGB").crop(b))
changed=np.any(v!=h,axis=2);assert changed.any()
out=dict(changed_pixels=int(changed.sum()),dom_text_empty=m["truth"]["dom_text"]=="",dom_color=m["truth"]["dom_color"],
         results={},eligible=False,abstention_reason="DOM color is not canvas paint; actual color pair only known from controlled caller-provided draw values")
for color in ("#501020","#eeeeee","#161616"):
    c=tuple(bytes.fromhex(color[1:]))
    count=int(np.all(v==c,axis=2).sum())
    changed_count=int((changed&np.all(v==c,axis=2)).sum())
    d=measure_color_regions("canvas-addendum.png",color,crop=q)
    assert d["matched_pixels"]==count and d["region"]["box_pixels"]==b
    out["results"][color]=dict(matched_pixels=count,changed_pixels=changed_count,query_equals_direct_mask=True)
Path("canvas-addendum-result.json").write_text(json.dumps(out,indent=2)+"\n")
