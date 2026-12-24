"""Frozen, local printed numeric center and table-cell evidence benchmark."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).parent
SOURCES = {
    "irs1968": ("https://www.irs.gov/pub/irs-soi/68inar.pdf", "f288c1e786bbbea1df3a0ec06a40ef2d0ca6a7da5d1fe5b2793470bf2aa83ca7"),
    "irs2022": ("https://www.irs.gov/pub/irs-pdf/p1304.pdf", "3832a33716fc034c684b5f7c79786763d3e06704ea7c060deb95d0a6c660f110"),
}
FONTS = {
    "sans": "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "serif": "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
}
# Actual printed targets transcribed from enlarged rendered raster before OCR.
# Windows are pixel coordinates in the described crop, half-open, not text-layer boxes.
REAL = [
    ("historic-dev", "dev", "irs1968", 13, False, [730,450,1040,590],
     [[3,86],[88,145],[147,247],[249,305]], [[47,60],[60,73],[73,87],[87,100]],
     [["4,143,414","5.6","1,366,229","0.2"],
      ["3,210,314","4.4","2,562,081","0.5"],
      ["7,467,095","10.1",None,"2.0"],
      ["5,896,399","8.0","14,653,921","2.6"]], "partial-rule scanned raster"),
    ("historic-confirm", "confirm", "irs1968", 14, False, [595,400,1000,540],
     [[3,83],[85,176],[177,264],[266,350]], [[33,48],[53,67],[67,80],[80,94]],
     [["61,288,708","538,296,039","83,682,987","102,635,253"],
      ["652,315","611,666","182,672","391,389"],
      ["5,108,964","7,576,200","1,602,000","3,311,440"],
      ["4,450,249","11,091,017","1,756,358","3,762,913"]], "partial-rule scanned raster"),
    ("modern-dev", "dev", "irs2022", 51, True, [500,310,1040,421],
     [[3,109],[112,217],[220,324],[327,432],[435,539]], [[5,26],[28,47],[49,68],[70,89],[91,110]],
     [["161,336,659","100.0","14,833,956,956","100.0","91,944"],
      ["3,254,225","2.0","-164,160,281",None,"-50,445"],
      ["8,195,783","5.1","19,538,869","0.1","2,384"],
      ["8,747,727","5.4","66,070,756","0.4","7,553"],
      ["9,642,322","6.0","120,502,825","0.8","12,497"]], "partial-boundary ruled born-digital render"),
    ("modern-confirm", "confirm", "irs2022", 52, True, [500,300,1040,411],
     [[3,109],[112,217],[220,324],[327,432],[435,539]], [[6,28],[30,48],[50,68],[70,89],[91,109]],
     [["3,254,225","2.0","-164,160,281",None,"-50,445"],
      ["8,195,783","5.1","19,538,869","0.1","2,384"],
      ["16,943,510","10.5","85,609,625","0.6","5,053"],
      ["26,585,832","16.5","206,112,450","1.4","7,753"],
      ["35,644,214","22.1","363,851,142","2.5","10,208"]], "partial-boundary ruled born-digital render"),
]
FAMILIES = ("full", "heavy", "partial", "low", "near", "unruled", "blank")
NUMERIC = re.compile(r"[-+]?(?:\$)?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?\Z")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def targets(values, xs, ys):
    return [
        {"row": i, "col": j, "value": val, "window": [xs[j][0], ys[i][0], xs[j][1], ys[i][1]]}
        for i,row in enumerate(values) for j,val in enumerate(row) if val is not None
    ]


def synthetic(split, family):
    # Confirmation uses different values, font, dimensions and grid placements.
    k = FAMILIES.index(family)
    dev = split == "dev"
    rng = random.Random((107709 if dev else 726401) + k * 417)
    rows, cols = 4, 3
    cw = 145 if dev else 159
    ch = 49 if dev else 53
    left, top = (24, 31) if dev else (32, 37)
    xs = [left + j*cw for j in range(cols+1)]
    ys = [top + i*ch for i in range(rows+1)]
    im = Image.new("RGB", (xs[-1]+28, ys[-1]+29), (238,238,238) if family=="low" else "white")
    draw = ImageDraw.Draw(im)
    if family not in ("unruled","blank"):
        ink = (178,178,178) if family=="low" else (18,18,18)
        thick = 8 if family == "heavy" else 2
        for y in ys:
            draw.line((xs[0],y,xs[-1],y), fill=ink, width=thick)
        for j,x in enumerate(xs):
            if family == "partial" and j in (1,2):
                # Only short header separators: no closed body grid to infer.
                draw.line((x,ys[0],x,ys[1]),fill=ink,width=thick)
            else:
                draw.line((x,ys[0],x,ys[-1]),fill=ink,width=thick)
    values=[]
    if family != "blank":
        font = ImageFont.truetype(FONTS["sans" if dev else "serif"], 20 if dev else 22)
        for i in range(rows):
            values.append([])
            for j in range(cols):
                if (i+j)%3 == 0:
                    value = f"{rng.randrange(1000,99999):,}"
                elif (i+j)%3 == 1:
                    value = f"-{rng.randrange(11,989)}.{rng.randrange(0,100):02}"
                else:
                    value = f"{rng.randrange(0,999)}.{rng.randrange(0,100):02}"
                values[i].append(value)
                # In near-rule cases put the text one pixel above the bottom rule.
                x=xs[j+1]-7
                y=ys[i+1]-2 if family=="near" else (ys[i]+ys[i+1])//2
                draw.text((x,y),value, font=font, fill=(120,120,120) if family=="low" else (10,10,10),
                          anchor="rb" if family=="near" else "rm")
        if family=="low":
            im=im.filter(ImageFilter.GaussianBlur(.55))
    labels=targets(values, list(zip(xs,xs[1:])), list(zip(ys,ys[1:]))) if values else []
    expect = "none" if family in ("unruled","blank") else "partial" if family=="partial" else "full"
    return im, dict(id=f"{split}-{family}",split=split,family=family,targets=labels,
                    structure=expect,grid=values if expect=="full" else None,
                    grid_bbox=[xs[0],ys[0],xs[-1],ys[-1]] if expect=="full" else None)


def prepare(root):
    root.mkdir(parents=True,exist_ok=True)
    for name,(url,digest) in SOURCES.items():
        source=root/(name+".pdf")
        if not source.exists():
            subprocess.run(["curl","-fLsS","--max-time","90","-o",str(source),url],check=True)
        if sha(source)!=digest:
            raise ValueError(f"source changed: {name}")
    cases=[]
    for ident,split,source,page,rotate,crop,xs,ys,values,family in REAL:
        pagepath=root/f"{source}-p{page}.png"
        subprocess.run(["pdftoppm","-f",str(page),"-l",str(page),"-r","160","-png","-singlefile",
                        str(root/(source+".pdf")),str(pagepath.with_suffix(""))],check=True)
        full=Image.open(pagepath)
        if rotate:
            full=full.transpose(Image.Transpose.ROTATE_270)
        im=full.crop(crop)
        path=root/f"{ident}.png"; im.save(path)
        cases.append(dict(id=ident,split=split,source=source,page=page,rotate_clockwise=rotate,crop=crop,
                          parent_sha256=sha(pagepath),family=family,size=list(im.size),sha256=sha(path),
                          targets=targets(values,xs,ys),structure="partial",grid=None,grid_bbox=None))
    for split in ("dev","confirm"):
        for family in FAMILIES:
            im, rec = synthetic(split,family)
            path=root/(rec["id"]+".png"); im.save(path)
            rec.update(size=list(im.size),sha256=sha(path))
            cases.append(rec)
    return dict(sources={n:dict(url=u,sha256=h) for n,(u,h) in SOURCES.items()},
                fonts={n:dict(path=p,sha256=sha(Path(p))) for n,p in FONTS.items()},cases=cases)


def numeric_state(tokens, expected):
    # Exact needs a sole full raw token; no joining or digit/punctuation repairs.
    if tokens == [expected]:
        return "exact"
    if any(NUMERIC.fullmatch(t) for t in tokens):
        return "wrong_or_ambiguous_numeric"
    return "fragment" if tokens else "missing"


def score(case, ocr, tables):
    w,h=case["size"]
    words=ocr.get("word_boxes",[])
    flat=[]
    for target in case["targets"]:
        x0,y0,x1,y1=target["window"]
        nearby=[z["text"] for z in words if x0<=z["cx"]*w<x1 and y0<=z["cy"]*h<y1]
        flat.append(dict(target=target,nearby=nearby,state=numeric_state(nearby,target["value"])))
    # Only known complete synthetic grids score association, requiring a unique
    # matching bbox and dimensions; partial real crops have no complete-grid truth.
    assoc=[]
    matches=[]
    if case["grid"] is not None:
        a=case["grid_bbox"]
        rows,cols=len(case["grid"]),len(case["grid"][0])
        for i,t in enumerate(tables.get("tables",[])):
            x0,y0,x1,y1=t["bbox"]
            b=[x0*w,y0*h,x1*w,y1*h]
            inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
            area=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter
            if inter/max(area,1)>=.9 and (t["rows"],t["cols"])==(rows,cols):
                matches.append(i)
        cell_grid=tables["tables"][matches[0]]["cells"] if len(matches)==1 else None
        for target in case["targets"]:
            r,c=target["row"],target["col"]
            value=cell_grid[r][c] if cell_grid is not None else None
            state = ("no_matching_grid" if len(matches)!=1 else "unavailable_cells" if value is None else
                     numeric_state(value.split(),target["value"]))
            assoc.append(dict(target=target,reported=value,state=state))
    return dict(flat=flat,association=assoc,matching_grids=matches,
                unmatched_tables=tables.get("count",0)-len(matches))


def run(root, manifest, split):
    import cv2
    from blindsight import extract
    cv2.setNumThreads(1)
    output=[]
    for case in manifest["cases"]:
        if case["split"]!=split:
            continue
        path=root/(case["id"]+".png")
        if sha(path)!=case["sha256"]: raise ValueError(f"fixture changed: {case['id']}")
        start=time.perf_counter()
        d=extract(str(path), modules=["ocr","tables"],ocr_word_limit=2000)
        o,t=d.get("ocr"),d.get("tables")
        elapsed=round((time.perf_counter()-start)*1000,1)
        row=dict(id=case["id"],family=case["family"],wall_ms=elapsed,
                 ocr_available=o.available,tables_available=t.available,
                 ocr=o.data,tables=t.data,metrics=score(case,o.data or {},t.data or {}))
        print(case["id"],len(row["metrics"]["flat"]),o.data.get("word_count"),t.data.get("count"),flush=True)
        output.append(row)
    return output


def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["prepare","dev","confirm"])
    p.add_argument("root",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    if a.command=="prepare":
        value=prepare(a.root)
    else:
        value=run(a.root,json.loads((HERE/"manifest.json").read_text()),a.command)
    a.output.write_text(json.dumps(value,indent=2)+"\n")

if __name__=="__main__":
    main()
