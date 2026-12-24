"""Freeze independent artist geometry and public-source hashes before implementation.

Run prepare.py WORK --download to acquire only the listed public-domain/CC0 files.
No downloaded source binaries are committed. Without --download, verify cached files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw

HERE = Path(__file__).parent
SOURCES = json.loads((HERE / "sources.json").read_text())
REPO = HERE.parent.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_synthetic(work):
    rows = []
    colors = [(22, 96, 189), (180, 29, 42), (15, 129, 70), (152, 44, 151), (230, 100, 20)]
    kinds = ["clean", "open", "jpeg", "large", "tall", "gap", "steep",
             "blank", "double_same", "double_color", "markers", "band", "mono",
             "no_axes", "table", "diagram", "two_panels", "cropped"]
    for split, seed in [("dev", 281), ("confirm", 621)]:
        rng = random.Random(seed)
        for i, kind in enumerate(kinds):
            w, h = (640 + rng.randrange(-35, 50), 410 + rng.randrange(-35, 40))
            if kind == "large":
                w, h = 1980, 1110
            if kind == "tall":
                w, h = 410, 630
            l, t, r, b = (round(w*.12), round(h*.13), round(w*.91), round(h*.82))
            ink = colors[(i + (split == "confirm") * 2) % len(colors)]
            bg = (244, 244, 244) if kind == "jpeg" else (255, 255, 255)
            im = Image.new("RGB", (w, h), bg)
            d = ImageDraw.Draw(im)
            sw = max(1, round(min(w, h)/245))
            if kind != "no_axes":
                if kind == "cropped":
                    l, t = 0, 0
                d.line([(l,t),(l,b),(r,b)], fill=(18,18,18), width=sw)
                if kind != "open":
                    d.line([(l,t),(r,t),(r,b)], fill=(18,18,18), width=sw)
                for j in range(1,5):
                    y = round(t+(b-t)*j/5)
                    d.line([(l+4,y),(r-4,y)],fill=(204,204,204),width=1)
                    d.line([(l-5,y),(l,y)],fill=(18,18,18))
                for j in range(1,8):
                    x = round(l+(r-l)*j/8)
                    d.line([(x,b),(x,b+5)],fill=(18,18,18))
                d.text((l,b+12),"Time",fill=(20,20,20))
                d.text((l,t-14),"Measured quantity",fill=(20,20,20))
            vals = [rng.randrange(17,83) for _ in range(9)]
            if kind == "steep":
                vals = [20, 85, 15, 81, 14, 82, 15, 76, 20]
            pts = [(round(l+5+(r-l-10)*j/8), round(t+(b-t)*v/100)) for j,v in enumerate(vals)]
            line_width = max(2, round(min(w,h)/150))
            positive = kind in {"clean","open","jpeg","large","tall","gap","steep"}
            gaps = []
            if positive or kind in {"double_same","double_color","mono","no_axes","cropped"}:
                d.line(pts, fill=(30,30,30) if kind=="mono" else ink, width=line_width)
                if kind == "gap":
                    a,c = round(l+.43*(r-l)),round(l+.51*(r-l))
                    d.rectangle((a,t+4,c,b-4), fill=bg)
                    gaps = [[a,c]]
                if kind.startswith("double"):
                    q = [(x,round(t+(b-t)*.10)) for x,y in pts]
                    d.line(q,fill=ink if kind=="double_same" else colors[(i+1+(split=="confirm")*2)%len(colors)],width=line_width)
            elif kind == "markers":
                for x,y in pts:
                    d.ellipse((x-4,y-4,x+4,y+4), fill=ink)
            elif kind == "band":
                d.polygon(pts+[(pts[-1][0],b-2),(pts[0][0],b-2)],fill=ink)
            elif kind == "table":
                for j in range(1,8):
                    x=round(l+(r-l)*j/8)
                    d.line([(x,t),(x,b)],fill=(40,40,40),width=sw)
                for j in range(8):
                    x=round(l+(r-l)*(j+.4)/8)
                    d.rectangle((x,t+20,x+13,t+31),fill=ink)
            elif kind == "diagram":
                y=round((t+b)/2)
                for a in (l+25,(l+r)//2,r-80):
                    d.rectangle((a,y-20,a+55,y+20),outline=ink,width=3)
                d.line([(l+80,y),((l+r)//2,y)],fill=ink,width=3)
            elif kind == "two_panels":
                # Same axes-like geometry in two disjoint regions: abstain, do not pick.
                d.rectangle((l,t,r,b),fill=bg)
                for a,c in ((l,(l+r)//2-12),((l+r)//2+12,r)):
                    d.rectangle((a,t,c,b),outline=(18,18,18),width=sw)
                    d.line([(a+5,t+35),(c-6,b-30)],fill=ink,width=line_width)
            name=f"{split}-{kind}."+("jpg" if kind=="jpeg" else "png")
            path=work/name
            if path.suffix==".jpg":
                im.save(path,quality=78,subsampling=0)
            else:
                im.save(path)
            rows.append(dict(id=f"{split}-{kind}", file=name, split=split, family="synthetic",
                             expected="trace" if positive else "abstain",
                             box=[l,t,r,b] if positive else None, points=pts if positive else [], gaps=gaps,
                             size=[w,h], sha256=digest(path), label_source="original artist geometry"))
    return rows


def prepare(work, download):
    work.mkdir(parents=True, exist_ok=True)
    rows = render_synthetic(work)
    for source in SOURCES:
        path=work/source["file"]
        if not path.exists() and download:
            req=urllib.request.Request(source["url"], headers={"User-Agent":"Blindsight benchmark (public chart reproducibility)"})
            with urllib.request.urlopen(req, timeout=50) as response:
                path.write_bytes(response.read())
        if digest(path)!=source["sha256"]:
            raise ValueError(f"source changed: {path.name}")
        if source.get("source_vector"):
            vector=source["source_vector"]
            vp=work/vector["file"]
            if not vp.exists() and download:
                req=urllib.request.Request(vector["url"], headers={"User-Agent":"Blindsight benchmark (public chart reproducibility)"})
                with urllib.request.urlopen(req, timeout=50) as response:
                    vp.write_bytes(response.read())
            if digest(vp)!=vector["sha256"]:
                raise ValueError("vector changed")
            root=ET.parse(vp).getroot()
            g=next(e for e in root.iter() if e.get("id")=="gnuplot_plot_1")
            p=next(e for e in g.iter() if e.tag.endswith("path") and e.get("stroke")=="rgb(  1, 133,  47)")
            # Separate the legend's two-point subpath from the actual series.
            segments=p.attrib["d"].split("M")
            series=max(segments,key=len)
            coords=re.findall(r"(\d+(?:\.\d+)?),(\d+(?:\.\d+)?)",series)
            assert len(coords)==60
            source={**source,"points":[[float(x)*source["size"][0]/1200,float(y)*source["size"][1]/580] for x,y in coords],
                    "label_source":"original SVG series path geometry, excluding legend"}
        rows.append(source)
    for file in ["bar_chart.png","app_ui.png","price_table.png","street_scene.jpg","landscape.jpg"]:
        path=REPO/"examples/images"/file
        rows.append(dict(id="repo-"+file, file=str(path.relative_to(REPO)), repo_file=True,
                         split="confirm", family="known repository controls", expected="abstain",
                         size=list(Image.open(path).size),sha256=digest(path)))
    manifest={"protocol":"fixed plot-trace benchmark 2026-12-24","fixtures":rows}
    return manifest


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=Path);p.add_argument("--download",action="store_true")
    a=p.parse_args();result=prepare(a.work,a.download)
    (a.work/"manifest.json").write_text(json.dumps(result,indent=2)+"\n")
