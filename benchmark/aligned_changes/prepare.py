"""Prepare reproducible local fixtures from licensed originals and seeded artwork."""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
from pathlib import Path
import subprocess

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("prior_prepare", HERE.parent / "image_relation" / "prepare.py")
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def crop(reference, variant, index):
    """Fresh, independently specified inverse sample map; not fitted by detector."""
    rh, rw = reference.shape[:2]
    theta = math.radians((14 if index % 2 else -19) if variant == "rotation" else 0)
    rot = np.array([[math.cos(theta), -math.sin(theta)], [math.sin(theta), math.cos(theta)]])
    scale = 1.17 if variant == "rotation" else 1.29
    qw, qh = max(96, round(rw*.66/scale)), max(72, round(rh*.66/scale))
    span = np.abs(rot) @ [qw-1, qh-1]
    scale = min(scale, (rw-8)/max(1, span[0]), (rh-8)/max(1, span[1]))
    linear = scale*rot
    half = np.abs(linear) @ [qw-1, qh-1] / 2
    lo, hi = half+3, np.array([rw-4, rh-4])-half
    center = lo+(hi-lo)*[.36+.19*(index%2), .61-.17*((index//2)%2)]
    M = np.column_stack((linear, center-linear@[ (qw-1)/2, (qh-1)/2 ]))
    return cv2.warpAffine(reference, M, (qw,qh),
                          flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP), M.tolist()


def bounds(w, h, position, size=(.17,.15)):
    cx,cy = position
    ww,hh = max(12,round(w*size[0])), max(12,round(h*size[1]))
    x,y = round(w*cx-ww/2),round(h*cy-hh/2)
    x=max(4,min(w-ww-4,x)); y=max(4,min(h-hh-4,y))
    return [x,y,x+ww,y+hh]


def edit(query, kind, index):
    q=query.copy(); h,w = q.shape[:2]
    pos = [(.37,.39),(.66,.62),(.36,.67),(.64,.35)][index%4]
    boxes=[]
    if kind in ("opaque","tint"):
        box=bounds(w,h,pos); x0,y0,x1,y1=box
        patch=q[y0:y1,x0:x1]
        if kind=="opaque":
            # Replace the selected patch with an opposite bright/dark color.
            # Choice only depends on pre-edit source pixels, never the candidate.
            level=28 if float(patch.mean())>=127 else 228
            patch[:]=[level, max(0,min(255,level+13)), max(0,level-12)]
        else:
            direction=-1 if float(patch.mean())>127 else 1
            patch[:]=np.clip(patch.astype(np.int16)+direction*17,0,255).astype(np.uint8)
        boxes=[box]
    elif kind=="two_patches":
        for p in [(.30,.29),(.70,.71)]:
            box=bounds(w,h,p,(.12,.13)); x0,y0,x1,y1=box
            patch=q[y0:y1,x0:x1]
            level=26 if float(patch.mean())>=127 else 231
            patch[:]=[level,level,level]
            boxes.append(box)
    elif kind=="stroke":
        x0,y0,x1,y1=bounds(w,h,pos,(.23,.09))
        v=25 if q[y0:y1,x0:x1].mean()>127 else 230
        thick=max(2, round(min(w,h)*.009))
        cv2.arrowedLine(q,(x0,y1-1),(x1-1,y0), (v,v,v),thick,cv2.LINE_8,tipLength=.25)
        yy,xx=np.nonzero(np.any(query!=q,axis=2))
        if len(xx):
            boxes=[[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)]]
    return q, boxes


def build(root):
    root.mkdir(parents=True,exist_ok=True)
    inputs=root/"inputs"; inputs.mkdir(exist_ok=True)
    source_dir=root/"sources"; source_dir.mkdir(exist_ok=True)
    sources=json.loads((HERE.parent/"image_relation"/"sources.json").read_text())
    rows=[]; cases=[]
    for source in sources:
        path=source_dir/source["file"]
        prior.fetch(path,source["url"],source["sha256"])
        target=inputs/(source["id"]+".png")
        if source.get("svg"):
            subprocess.run(["inkscape",str(path),"-w","960","-b","white","-y","1","-o",str(target)],check=True)
        else:
            prior.save(target,prior.load(path))
        rgb=prior.load(target)
        rows.append({**source,"reference":target.name,"raster_sha256":prior.sha(target),"size":[rgb.shape[1],rgb.shape[0]]})
    for split,seed in [("dev",311),("confirm",907),("confirm",1103)]:
        name=f"mock-{seed}"; target=inputs/(name+".png")
        prior.save(target,prior.mock(seed,"review"))
        rows.append({"id":name,"split":split,"family":"synthetic-interface","reference":target.name,
                     "raster_sha256":prior.sha(target),"size":[960,640]})
    for i,row in enumerate(rows):
        reference=prior.load(inputs/row["reference"])
        # Same source belongs to only one split. Current edits are fresh; no
        # candidate or existing locator result chooses these cases.
        variants=[("rotation","unchanged"),("jpeg","unchanged"),("rotation","opaque"),
                  ("jpeg","opaque"),("rotation","tint")]
        if i%2==0: variants.append(("jpeg","two_patches"))
        if i%3==0: variants.append(("rotation","stroke"))
        for variant,kind in variants:
            q,M=crop(reference,variant,i)
            original=q.copy()
            if kind!="unchanged": q,boxes=edit(q,kind,i)
            else: boxes=[]
            name=f"{row['id']}-{variant}-{kind}"
            file=name+(".jpg" if variant=="jpeg" else ".png")
            prior.save(inputs/file,q,quality=54 if variant=="jpeg" else None)
            # Region truth references the intended edit extent, not a JPEG
            # residual or detector-derived mask. Bounding boxes use half-open pixels.
            cases.append({"id":name,"split":row["split"],"family":row["family"],"variant":variant,
                          "kind":kind,"query":file,"reference":row["reference"],
                          "query_size":[q.shape[1],q.shape[0]],"reference_size":row["size"],
                          "query_sha256":prior.sha(inputs/file),"reference_sha256":row["raster_sha256"],
                          "truth":M,"boxes":boxes,"changed_before_encoding_pixels":int(np.any(q!=original,axis=2).sum())})
    def neg(name,split,q,r):
        a,b=prior.load(inputs/q),prior.load(inputs/r)
        cases.append({"id":name,"split":split,"family":"negative","variant":"negative","kind":"unmatched",
                      "query":q,"reference":r,"query_size":[a.shape[1],a.shape[0]],"reference_size":[b.shape[1],b.shape[0]],
                      "query_sha256":prior.sha(inputs/q),"reference_sha256":prior.sha(inputs/r),"truth":None,"boxes":[]})
    for split,pairs in [("dev",[("rose","rocks"),("produce","pears")]),
                        ("confirm",[("radishes","fruit"),("sunflower","garden"),("uspop","watertown"),
                                    ("diagram-shannon","diagram-clean"),("mock-907","mock-1103")])]:
        for a,b in pairs:
            neg(a+"-vs-"+b,split,a+"-rotation-unchanged.png",b+".png")
    for split,seed in [("dev",65),("confirm",391),("confirm",717)]:
        tile=prior.patterned(seed)
        repeat=np.full((540,930,3),245,np.uint8)
        repeat[20:220,35:315]=tile; repeat[300:500,605:885]=tile
        qf=f"repeat-{seed}-q.png"; rf=f"repeat-{seed}-r.png"
        prior.save(inputs/qf,tile);prior.save(inputs/rf,repeat)
        neg(f"repeat-{seed}",split,qf,rf)
        q=prior.mock(seed);r=prior.mock(seed+7);q[35:190,50:310]=r[35:190,50:310]
        qf=f"partial-{seed}-q.png";rf=f"partial-{seed}-r.png"
        prior.save(inputs/qf,q);prior.save(inputs/rf,r)
        neg(f"partial-{seed}",split,qf,rf)
    return {"sources":rows,"cases":cases}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("--freeze",action="store_true")
    a=p.parse_args();data=build(a.root)
    dst=HERE/"manifest.json"
    if a.freeze: dst.write_text(json.dumps(data,indent=2)+"\n")
    elif json.loads(dst.read_text())!=data: raise SystemExit("frozen fixture manifest differs")
    print(len(data["sources"]), "source rasters;",len(data["cases"]), "pairs")
