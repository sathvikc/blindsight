"""Post-hoc witness audit of measured V2 outputs, no detector tuning."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import cv2
import sys

HERE=Path(__file__).parent
REPO=HERE.parent.parent
sys.path.insert(0,str(REPO))
from blindsight.context import load_context

MANIFEST={r["id"]:r for m in ("manifest.json","manifest2.json") for r in json.loads((HERE/m).read_text())["fixtures"]}


def audit(work, files):
    axes=points=0
    for file in files:
        for row in json.loads(file.read_text()):
            meta=MANIFEST[row["id"]]
            path=REPO/meta["file"] if meta.get("repo_file") else work/meta["file"]
            ctx=load_context(str(path));h,w=ctx.gray.shape
            data=row["data"]
            corner=data["corner"]
            if corner:
                for name, horizontal in (("left",False),("bottom",True)):
                    a,b,c,d=corner[name+"_strip"]
                    x,y,x1,y1=round(a*w),round(b*h),round(c*w),round(d*h)
                    record=corner[name+"_support"]
                    rgb=ctx.rgb[y:y1,x:x1]
                    mask=(ctx.gray[y:y1,x:x1]<=record["threshold"])&(np.ptp(rgb,axis=2)<=45)
                    support=mask.any(axis=0 if horizontal else 1)
                    missing=np.flatnonzero(~support)
                    gap=max((len(p) for p in np.split(missing,np.flatnonzero(np.diff(missing)>1)+1)),default=0)
                    assert len(support)==record["span"]
                    assert int(support.sum())==record["neutral_pixels_witnessed_columns" if horizontal else "neutral_pixels_witnessed_rows"]
                    assert gap==record["max_missing_run"]<=4
                    assert float(support.mean())>=.95
                    axes+=1
            if data["trace"]:
                hsv=cv2.cvtColor(ctx.rgb,cv2.COLOR_RGB2HSV)
                for point in data["trace"]["samples"]:
                    if point["state"]!="observed":continue
                    x,y=int(point["x"]*w),int(point["y"]*h)
                    ra,rb=map(lambda q:round(q*h),point["run"])
                    assert ra<=y<rb
                    ink=ctx.rgb[ra:rb,x]
                    assert np.all(np.ptp(ink,axis=1)>=26)
                    assert np.all(hsv[ra:rb,x,1]>=45) and np.all(hsv[ra:rb,x,2]>=45)
                    points+=1
    return axes,points


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=Path);p.add_argument("files",nargs="+",type=Path);a=p.parse_args()
    print("verified actual neutral axis strip witnesses and chromatic sample runs:",audit(a.work,a.files))
