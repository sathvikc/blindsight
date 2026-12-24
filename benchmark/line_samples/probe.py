"""Benchmark-only caller-directed visible color samples; never a chart parser."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import random
import sys
import time
from urllib.request import urlopen
from PIL import Image, ImageDraw
import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from blindsight import extract

HERE = Path(__file__).resolve().parent
SEEDS = {"dev": 7629431, "confirm": 1597325}
FAMILIES = ("rising", "falling", "oscillating", "cross_color", "gaps",
            "same_color", "band", "scattered", "decoration", "blank")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")


def prepare(root):
    """Generate labeled original images and normalize four verified PD originals.

    Read only dimensions/pixels; do not read metadata. Source URLs may change;
    exact hash checking is mandatory.
    """
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    for split, seed in SEEDS.items():
        rng = random.Random(seed)
        w, h = (720, 480) if split == "dev" else (830, 550)
        l, t, r, b = (80, 65, w-42, h-60)
        xs = [round(l+(r-l)*i/8) for i in range(1,8)]
        color = (31,111,194) if split == "dev" else (167,52,128)
        other = (201,76,28) if split == "dev" else (20,139,78)
        pale = (244,247,250)
        def p(v):
            return round(t+(b-t)*v)
        ysets = {
            "rising": [.82,.73,.68,.58,.48,.37,.24,.17,.12],
            "falling": [.13,.25,.32,.44,.51,.65,.72,.76,.83],
            "oscillating": [.65,.24,.72,.33,.81,.19,.75,.29,.60],
            "cross_color": [.79,.70,.62,.53,.45,.37,.29,.18,.15],
            "gaps": [.78,.67,.62,.52,.44,.38,.30,.25,.15],
            "same_color": [.27,.32,.30,.34,.29,.33,.31,.30,.27],
            "scattered": [.62,.30,.73,.45,.22,.58,.37,.71,.42],
        }
        allx = [l, *xs, r]
        # Artist supplies exact vertices. Use independent positions with modest
        # geometric variation, not decoded colors, to derive expected samples.
        for family in FAMILIES:
            if family == "decoration":
                # Exact pixel counterpart within split. Semantics not inferable
                # from the same raster; sample evidence remains physically valid.
                src = next(row for row in rows if row["id"] == split+"-oscillating")
                im = Image.open(root/src["file"]).convert("RGB")
                tests = src["samples"]
            else:
                im = Image.new("RGB",(w,h), pale)
                d = ImageDraw.Draw(im)
                d.rectangle((l,t,r,b), fill="white", outline=(70,70,70),width=2)
                for tick in range(1,5):
                    y=p(tick/5); d.line((l,y,r,y),fill=(211,217,220),width=1)
                    d.text((l-35,y-6), str(100-tick*20), fill=(30,30,30))
                for i,x in enumerate(xs):
                    d.text((x-7,b+9),str(i+1),fill=(30,30,30))
                d.text((l,20),"Visible samples",fill=(30,30,30))
                d.text((r-95,36),"series A",fill=color if family!="blank" else (30,30,30))
                tests=[]
                if family in ysets:
                    ys=[p(v+rng.uniform(-.018,.018)) for v in ysets[family]]
                    width=3 if split=="dev" else 5
                    if family=="gaps":
                        # Three independent segments; x indices 2 and 5 are
                        # intentionally far from any drawn segment.
                        for start,end in ((0,1),(3,4),(6,8)):
                            d.line(list(zip(allx[start:end+1],ys[start:end+1])),fill=color,width=width)
                        gaps={2,5}
                    elif family=="scattered":
                        for i in (1,3,5,7):
                            x,y=allx[i],ys[i]; rr=4 if split=="dev" else 6
                            d.ellipse((x-rr,y-rr,x+rr,y+rr),fill=color)
                        gaps={2,4,6}
                    else:
                        d.line(list(zip(allx,ys)),fill=color,width=width,joint="curve")
                        gaps=set()
                        if family=="cross_color":
                            d.line(list(zip(allx,[p(.23+i*.07) for i in range(9)])),fill=other,width=width)
                        if family=="same_color":
                            d.line(list(zip(allx,[p(.73-i*.01) for i in range(9)])),fill=color,width=width)
                    for i,x in enumerate(xs,1):
                        status="absent" if i in gaps else ("ambiguous" if family=="same_color" else "unique")
                        # Different-color crossing can occlude the selected
                        # color; skip the one explicit crossing sample if needed.
                        if family=="cross_color" and abs(ys[i]-p(.23+i*.07))<10:
                            continue
                        tests.append({"x":x,"status":status,**({"y":ys[i],"tolerance":8} if status=="unique" else {})})
                elif family=="band":
                    d.rectangle((l+10,p(.23),r-10,p(.72)),fill=color)
                    tests=[{"x":x,"status":"ambiguous"} for x in xs]
                else:
                    tests=[{"x":x,"status":"absent"} for x in xs]
            name=split+"-"+family
            file=root/(name+".png")
            im.save(file,compress_level=6)
            rows.append(dict(id=name,file=file.name,split=split,kind="synthetic",
                family=family,sha256=sha(file),width=w,height=h,roi=[l+2,t+2,r-1,b-1],
                rgb=list(color),samples=tests))
    # Real labels transcribed visually on the recorded preview dimensions;
    # scaled to original raster samples with declared approximate tolerance.
    for s in json.loads((HERE/"sources.json").read_text()):
        source=root/s["file"]
        if not source.exists():
            with urlopen(s["url"],timeout=60) as response:
                source.write_bytes(response.read())
        if sha(source)!=s["sha256"]:
            raise ValueError("Public source rendition changed: "+s["id"])
        with Image.open(source) as original:
            image=original.convert("RGB")
        pw,ph=s["preview_wh"]; w,h=image.size
        sx=lambda x: round(x*w/pw)
        sy=lambda y: round(y*h/ph)
        file=root/("real-"+s["id"]+".png")
        image.save(file,compress_level=6)
        rows.append(dict(id="real-"+s["id"],file=file.name,split=s["split"],kind="public-domain",
            family=s["id"],sha256=sha(file),width=w,height=h,
            roi=[sx(s["roi"][0]),sy(s["roi"][1]),sx(s["roi"][2]),sy(s["roi"][3])],
            rgb=s["rgb"],samples=[{"x":sx(x),"y":sy(y),"status":"unique","tolerance":max(3,sy(13))}
                                  for x,y in s["xy"]]))
    save_json(root/"manifest.json",rows)


def sample_column(rgb, roi, target, x):
    """Conditional one-column color run, not a line/series/axis classifier."""
    if max(target)-min(target)<35:
        return {"status":"unsupported-monochrome"}
    l,t,r,b=roi
    if not l<=x<r:
        return {"status":"out-of-roi"}
    pixels=rgb[t:b,x].astype(np.int32)
    delta=pixels-np.array(target,dtype=np.int32)
    mask=(delta**2).sum(axis=1)<=70**2
    indices=np.flatnonzero(mask)
    if not len(indices):
        return {"status":"absent"}
    spans=np.split(indices,np.flatnonzero(np.diff(indices)>1)+1)
    if len(spans)!=1 or len(spans[0])>0.12*(b-t):
        return {"status":"ambiguous"}
    lo,hi=int(spans[0][0])+t,int(spans[0][-1])+t
    return {"status":"sample","y":(lo+hi)/2,"span":[lo,hi]}


def measure(root, split, output):
    cv2.setNumThreads(1)
    rows=[]
    for row in json.loads((root/"manifest.json").read_text()):
        if row["split"]!=split: continue
        path=root/row["file"]
        if sha(path)!=row["sha256"]: raise ValueError("fixture hash mismatch")
        a=time.perf_counter_ns()
        desc=extract(str(path),modules=["stats","colors","regions","structure","shapes","ocr"])
        elapsed=(time.perf_counter_ns()-a)/1e6
        data=desc.to_json()
        # Source path is a scratch location, not output evidence.
        data.pop("source",None)
        with Image.open(path) as im: rgb=np.asarray(im.convert("RGB"))
        observations=[sample_column(rgb,row["roi"],row["rgb"],s["x"]) for s in row["samples"]]
        rows.append(dict(id=row["id"],descriptor=data,conditional=observations,wall_ms=round(elapsed,3)))
    save_json(output,rows)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["prepare","dev","confirm"])
    p.add_argument("folder",type=Path)
    p.add_argument("output",type=Path,nargs="?")
    a=p.parse_args()
    if a.mode=="prepare": prepare(a.folder)
    elif not a.output: p.error("output required")
    else: measure(a.folder,a.mode,a.output)

if __name__=="__main__": main()
