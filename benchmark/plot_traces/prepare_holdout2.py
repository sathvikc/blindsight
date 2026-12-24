"""Second genuinely fresh public-image confirmation, frozen before axis fixes."""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image
import urllib.request
from prepare import digest

HERE=Path(__file__).parent
SOURCES=json.loads((HERE/"holdout2.json").read_text())


def fetch(path,url,sha,download):
    if not path.exists() and download:
        req=urllib.request.Request(url,headers={"User-Agent":"Blindsight benchmark (public chart reproducibility)"})
        with urllib.request.urlopen(req,timeout=50) as response:
            path.write_bytes(response.read())
    assert digest(path)==sha, path


def prepare(work,download):
    rows=[]
    for row in SOURCES:
        path=work/row["file"]
        if "source_file" in row:
            original=work/row["source_file"]
            fetch(original,row["url"],row["source_sha256"],download)
            image=Image.open(original).convert("RGBA")
            white=Image.new("RGBA",image.size,"white")
            white.alpha_composite(image)
            white.convert("RGB").save(path)
            assert digest(path)==row["sha256"]
        else:
            fetch(path,row["url"],row["sha256"],download)
        if "vector" in row:
            source=row["vector"]
            vp=work/source["file"]
            fetch(vp,source["url"],source["sha256"],download)
            root=ET.parse(vp).getroot()
            if "group" in source:
                g=next(e for e in root.iter() if e.get("id")==source["group"])
                p=next(e for e in g.iter() if e.tag.endswith("path") and e.get("stroke")==source["stroke"])
            else:
                p=next(e for e in root.iter() if e.tag.endswith("path") and source["style"] in e.get("style",""))
            d=p.get("d")
            assert not re.search(r"[CQAHVZcqahvz]",d)
            nums=re.findall(r"[-+]?\d+(?:\.\d+)?",d)
            pairs=list(zip(nums[::2],nums[1::2]))
            assert len(pairs)>=8
            w,h=row["size"];vw,vh=source["viewbox"]
            points=[[float(x)*w/vw,float(y)*h/vh] for x,y in pairs]
            assert all(x[0]<y[0] for x,y in zip(points,points[1:]))
            row={**row,"points":points,"label_source":"original SVG line path geometry at raster dimensions"}
        rows.append(row)
    return {"protocol":"second fixed public holdout before bounded axis-evidence repair","fixtures":rows}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=Path);p.add_argument("--download",action="store_true")
    a=p.parse_args();a.work.mkdir(parents=True,exist_ok=True)
    (a.work/"manifest2.json").write_text(json.dumps(prepare(a.work,a.download),indent=2)+"\n")
