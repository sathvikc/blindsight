"""Freeze the browser capture truth, exact pixels and no-source-change controls."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw

root=Path(sys.argv[1]); out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
capture=json.loads((root/"capture.json").read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(c):
    p=root/c["file"]
    if sha(p)!=c["sha256"]:raise ValueError("capture changed "+str(p))
    with Image.open(p) as im:return im.convert("RGB")
def box(c):return c["geometry"]["box"]
def sizes(c):x,y,x1,y1=box(c);return x1-x,y1-y
def save(im,name):
    p=out/(name+".png");im.save(p);return {"file":p.name,"sha256":sha(p),"size":list(im.size)}
def ref(c):
    p=root/c["file"]
    if sha(p)!=c["sha256"]:raise ValueError(p)
    return {"file":c["file"],"sha256":c["sha256"],"size":c["geometry"]["viewport"],"directory":"capture"}
def difference(a,b):
    if a.size!=b.size:return None
    d=np.abs(np.asarray(a).astype(np.int16)-np.asarray(b).astype(np.int16))
    return {"fraction_any_channel_gt5":float((d.max(axis=2)>5).mean()),"mean_rgb_error":float(d.mean())}
groups={}
for c in capture["cases"]: groups.setdefault((c["source"],c["target"]),{})[c["variant"]]=c
pairs=[]
for (source,target),g in groups.items():
    light=g["light"]
    if not light["valid"]:raise ValueError(f"invalid light target {source}/{target}")
    q=load(light).crop(box(light))
    qp=save(q,f"{source}-{target}-query")
    for variant in ("light","dark","shift","forced","missing","clipped","reflow"):
        c=g[variant]
        observed=load(c).crop(box(c)) if c["valid"] else None
        d=difference(q,observed) if observed else None
        expected=box(c) if c["valid"] and sizes(c)==q.size else None
        if variant=="light": kind="identity"
        elif variant in ("dark","shift","forced"):
            kind="positive" if expected is not None and d["fraction_any_channel_gt5"]>=.01 else "unchanged" if expected is not None else "out_of_scope"
        elif variant=="reflow":kind="reflow_same_size" if expected is not None else "out_of_scope"
        else:
            base=g["dark"]
            dark=load(base).crop(box(base)) if base["valid"] else None
            d=difference(dark,observed) if dark and observed else None
            kind="negative" if d and d["fraction_any_channel_gt5"]>=.01 else "noninformative_control"
            expected=None
        pairs.append({"id":f"{source}-{target}-{variant}","source":source,"target":target,"variant":variant,
                      "kind":kind,"query":qp,"reference":ref(c),"expected":expected,"difference":d})
    dark=g["dark"]
    if dark["valid"] and sizes(dark)==q.size:
        patch=load(dark).crop(box(dark));w,h=patch.size
        # Two intentionally identical fragments of actual browser pixels.
        # Background matches the patch corner. These are not new browser captures.
        canvas=Image.new("RGB",(w+80,2*h+100),patch.getpixel((0,0)))
        canvas.paste(patch,(20,20));canvas.paste(patch,(40,h+60))
        pairs.append({"id":f"{source}-{target}-duplicates","source":source,"target":target,"variant":"duplicates",
                      "kind":"ambiguous","query":qp,"reference":save(canvas,f"{source}-{target}-duplicates"),
                      "expected":None,"true_duplicate_boxes":[[20,20,20+w,20+h],[40,h+60,40+w,2*h+60]]})
    # Matched query from the first target per family against next actual
    # family's first target dark viewport. Source labels don't imply
    # different raster geometry, so any match is a source-level error.
first={}
for (source,target),g in groups.items():first.setdefault(source,(target,g))
ids=list(first)
for i,source in enumerate(ids):
    target,g=first[source]
    other=ids[(i+1)%len(ids)]
    r=first[other][1]["dark"]
    qpath=out/f"{source}-{target}-query.png"
    pairs.append({"id":f"{source}-cross-{other}","source":source,"target":target,"variant":"cross",
                  "kind":"negative","query":{"file":qpath.name,"sha256":sha(qpath),"size":list(sizes(g["light"]))},
                  "reference":ref(r),"expected":None})
# Two independent synthetic controls, not real source evidence.
flat=Image.new("RGB",(128,64),"white");flatref=Image.new("RGB",(700,500),"#202020")
stripe=Image.new("RGB",(700,500),"white");d=ImageDraw.Draw(stripe)
for x in range(0,700,8):d.rectangle((x,0,x+3,499),fill="black")
for name,q,r in [("flat",flat,flatref),("stripes",stripe.crop((0,0,128,64)),stripe)]:
    pairs.append({"id":"control-"+name,"source":"synthetic","target":name,"variant":name,"kind":"ambiguous",
                  "query":save(q,"control-"+name+"-q"),"reference":save(r,"control-"+name+"-r"),"expected":None})
f={"capture":capture,"pairs":pairs}
payload=json.dumps(f,ensure_ascii=False,separators=(",",":")).encode()
path=Path(__file__).with_name("freeze.json.gz")
path.write_bytes(gzip.compress(payload,mtime=0))
print("pairs",len(pairs),"freeze",sha(path))
from collections import Counter
print(Counter(c["kind"] for c in pairs))
for c in pairs:
    if c["kind"] in {"out_of_scope","noninformative_control","unchanged"}:
        print(c["id"],c["kind"],c["difference"])
