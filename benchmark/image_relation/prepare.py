"""Explicit fixture preparation; no runtime download or public raster committed."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
from urllib.parse import quote
from urllib.request import Request, urlopen

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    with Image.open(path) as im:
        return np.array(im.convert("RGB"))

def save(path, rgb, quality=None):
    im = Image.fromarray(rgb)
    if quality:
        im.save(path, quality=quality, subsampling=2)
    else:
        im.save(path)

def fetch(path, url, digest):
    if not path.exists():
        request = Request(url, headers={"User-Agent": "BlindsightImageRelationBenchmark/0.11 (https://github.com/sathvikc/blindsight)"})
        with urlopen(request, timeout=45) as response:
            path.write_bytes(response.read(30_000_001))
    if sha(path) != digest:
        raise ValueError(f"Source changed: {path.name}")

def mock(seed, layout="dashboard"):
    # Fixed seed and bundled Pillow bitmap font; generated illustration, not a screenshot.
    rng = np.random.default_rng(seed)
    im = Image.new("RGB", (960, 640), "#e9eef6")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 959, 82), fill="#15233a")
    d.text((36, 22), "Example workspace " + str(seed), fill="white", font=ImageFont.load_default(size=24))
    colors = ["#1d5c94", "#228c72", "#d0842d", "#8f4e98", "#c24851"]
    for i in range(4):
        x = 24 + i * 232
        d.rounded_rectangle((x, 96, x+218, 223), radius=12, fill="white", outline="#a6b6cb", width=2)
        d.text((x+16, 112), f"{layout} metric {i+1}", fill="#233a55", font=ImageFont.load_default(size=14))
        d.text((x+16, 148), str(rng.integers(100, 10000)), fill=colors[i], font=ImageFont.load_default(size=30))
        for j in range(8):
            h = int(rng.integers(6, 40)); d.rectangle((x+20+j*23, 214-h, x+29+j*23, 214), fill=colors[i])
    for row in range(5):
        y = 247 + row * 65
        d.rounded_rectangle((23, y, 937, y+58), radius=6, fill="white", outline="#bfcce0")
        for i in range(6):
            x = 42 + i * 149
            d.text((x,y+12), f"{rng.integers(1000, 9999)} / {i+1}", font=ImageFont.load_default(size=14), fill="#2e3d4a")
            d.rectangle((x,y+38,x+int(rng.integers(20,120)),y+43), fill=colors[(row+i)%5])
    return np.array(im)

def patterned(seed):
    # A textured but repetitive tile, using identical random glyphs and strokes.
    rng = np.random.default_rng(seed)
    im = Image.new("RGB", (280, 200), "#f8efdc")
    d = ImageDraw.Draw(im)
    for j in range(45):
        x,y=map(int,rng.integers([4,4],[265,185]))
        r=int(rng.integers(2,10)); c=tuple(map(int,rng.integers(20,225,3)))
        d.ellipse((x,y,x+r,y+r), fill=c)
        d.line((x,y,x+int(rng.integers(2,18)),y+int(rng.integers(2,18))), fill=c, width=2)
    return np.array(im)

def transform(ref, kind, index):
    rh,rw=ref.shape[:2]
    # Ground truth is query pixel centers -> reference pixel centers.
    angle = {"crop":0, "rotate":(-23 if index%2 else 17), "reencode":0, "quarter":90}[kind]
    theta=math.radians(angle)
    rot=np.array([[math.cos(theta),-math.sin(theta)],[math.sin(theta),math.cos(theta)]])
    # Quarter turn fits portrait or landscape.
    extent_w,extent_h=(rh,rw) if kind=="quarter" else (rw,rh)
    fraction={"crop":.64,"rotate":.55,"reencode":.95,"quarter":.58}[kind]
    # Variable native scale; query dimensions are independent of candidate.
    scale={"crop":1.20,"rotate":1.55,"reencode":1.65,"quarter":1.05}[kind]
    qw=max(96, round(extent_w*fraction/scale)); qh=max(72,round(extent_h*fraction/scale))
    dims=np.array([qw-1,qh-1],dtype=float)
    span=np.abs(rot)@dims
    scale=min(scale, (rw-6)/max(span[0],1), (rh-6)/max(span[1],1))
    A=scale*rot
    # Shift crop center, but keep within image after arbitrary angle.
    half=np.abs(A)@dims/2
    lo=half+2; hi=np.array([rw-3,rh-3])-half
    center=lo+(hi-lo)*np.array([.44+.12*(index%2),.38+.16*((index//2)%2)])
    t=center-A@(dims/2)
    M=np.column_stack((A,t))
    query=cv2.warpAffine(ref,M,(qw,qh),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
    return query,M.tolist()

def build(root):
    root.mkdir(parents=True,exist_ok=True)
    sources=root/"sources"; sources.mkdir(exist_ok=True)
    inputs=root/"inputs"; inputs.mkdir(exist_ok=True)
    rows=json.loads((HERE/"sources.json").read_text())
    source_rows=[]
    for row in rows:
        path=sources/row["file"]
        fetch(path,row["url"],row["sha256"])
        if row.get("svg"):
            target=inputs/(row["id"]+".png")
            subprocess.run(["inkscape",str(path),"-w","960","-b","white","-y","1","-o",str(target)],check=True)
        else:
            target=inputs/(row["id"]+".png")
            save(target,load(path))
        pix=load(target)
        source_rows.append({**row,"ref":target.name,"raster_sha256":sha(target),"size":[pix.shape[1],pix.shape[0]]})
    for split,seed in [("dev",73),("confirm",197),("confirm",863)]:
        id=f"mock-{seed}"
        target=inputs/(id+".png")
        save(target,mock(seed))
        source_rows.append({"id":id,"split":split,"family":"synthetic-interface","ref":target.name,
                            "raster_sha256":sha(target),"size":[960,640]})
    cases=[]
    for i,row in enumerate(source_rows):
        ref=load(inputs/row["ref"])
        kinds=["crop","rotate","reencode"]+ (["quarter"] if i%3==0 else [])
        for kind in kinds:
            name=row["id"]+"-"+kind
            q,M=transform(ref,kind,i)
            qfile=name+(".jpg" if kind in ("rotate","reencode") else ".png")
            save(inputs/qfile,q,quality=72 if kind=="rotate" else 48 if kind=="reencode" else None)
            cases.append({"id":name,"split":row["split"],"family":row["family"],"kind":kind,"expect":"map",
                          "reference":row["ref"],"query":qfile,"query_sha256":sha(inputs/qfile),
                          "reference_sha256":row["raster_sha256"],"size":[q.shape[1],q.shape[0]],"reference_size":row["size"],"truth":M})
    def neg(name,split,ref,query,kind):
        r=load(inputs/ref); q=load(inputs/query)
        cases.append({"id":name,"split":split,"family":"negative","kind":kind,"expect":"abstain","reference":ref,"query":query,
                      "size":[q.shape[1],q.shape[0]],"reference_size":[r.shape[1],r.shape[0]],
                      "reference_sha256":sha(inputs/ref),"query_sha256":sha(inputs/query)})
    # Same-category photographs and similar charts or interface layout, not random-only negatives.
    for split,pairs in [("dev",[("produce","pears"),("rocks","rose"),("diagram-feedback","reserves")]),
                        ("confirm",[("radishes","fruit"),("fruit","peaches"),("sunflower","garden"),("balanced","plains"),
                                    ("uspop","watertown"),("sales","uspop"),("diagram-shannon","diagram-clean"),
                                    ("mock-197","mock-863"),("diagram-basic","diagram-shannon")])]:
        for a,b in pairs:
            neg(a+"-vs-"+b,split,a+".png",b+"-crop.png","different same-category rasters")
    for split,seed in [("dev",11),("confirm",201),("confirm",333)]:
        # Exact repeated feature tile at two disjoint locations; no unique mapping.
        tile=patterned(seed)
        rr=np.full((530,920,3),247,np.uint8)
        rr[35:235,55:335]=tile
        rr[285:485,585:865]=tile
        rf=f"repeat-{seed}.png"; qf=f"repeat-{seed}-query.png"
        save(inputs/rf,rr); save(inputs/qf,tile)
        neg(f"repeat-{seed}",split,rf,qf,"ambiguous exact duplicate")
        # Lattice with identical periodic structure.
        flat=np.full((500,800,3),245,np.uint8)
        for y in range(20,500,40):
            for x in range(20,800,40):
                cv2.circle(flat,(x,y),10,(40,70,110),2)
        rf=f"lattice-{seed}.png"; qf=f"lattice-{seed}-query.png"
        save(inputs/rf,flat); save(inputs/qf,flat[80:400,120:600])
        neg(f"lattice-{seed}",split,rf,qf,"periodic exact crop")
        rf=f"flat-{seed}.png";qf=f"flat-{seed}-query.png"
        save(inputs/rf,np.full((500,800,3),80,np.uint8));save(inputs/qf,np.full((200,350,3),80,np.uint8))
        neg(f"flat-{seed}",split,rf,qf,"identical featureless area")
        # One matching patch in a mostly unrelated synthetic interface.
        r=mock(seed); q=mock(seed+17); q[10:195,30:320]=r[10:195,30:320]
        rf=f"partial-{seed}.png";qf=f"partial-{seed}-query.png"
        save(inputs/rf,r);save(inputs/qf,q)
        neg(f"partial-{seed}",split,rf,qf,"one shared patch; not whole query")
    return {"sources":source_rows,"cases":cases}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("--freeze",action="store_true")
    a=p.parse_args(); result=build(a.root)
    serialized=json.dumps(result,indent=2)+"\n"
    if a.freeze:
        (HERE/"manifest.json").write_text(serialized)
    elif json.loads((HERE/"manifest.json").read_text())!=result:
        raise SystemExit("fixture manifest differs")
    print(len(result["sources"]), "sources;",len(result["cases"]),"pairs")
