"""Exact rank verification, isolated median timing, and paired raw summary."""
from __future__ import annotations
import json
from pathlib import Path
from statistics import median
import sys
import time

import numpy as np
from PIL import Image
from blindsight.modules import ocr
import candidate

def verify(folder):
    for a in range(256):
        for b in range(256):
            pair = np.array([[a,b]], dtype=np.uint8)
            assert candidate._median_luminance(pair) == (a+b)//2
    print(json.dumps(dict(exact_two_pixel_cases=65536)))
    cases = json.loads(Path(__file__).with_name("cases.json").read_text())
    for row in cases:
        with Image.open(folder/(row["id"]+".png")) as im:
            gray=ocr._to_gray(im)
        old=lambda: int(np.median(gray))
        new=lambda: candidate._median_luminance(gray)
        oldval,newval=old(),new()
        assert oldval==newval
        times=[]
        for i in range(8):
            sample={}
            methods=[("old",old),("new",new)]
            for label,fn in methods if i%2==0 else methods[::-1]:
                start=time.perf_counter()
                value=fn()
                sample[label]=round((time.perf_counter()-start)*1000,4)
                assert value==oldval
            times.append(sample)
        print(json.dumps(dict(id=row["id"],median=oldval,times=times)))

def summary(path):
    rows=[json.loads(line) for line in path.read_text().splitlines()]
    for row in sorted({r["id"] for r in rows}):
        for mode in ("forced-deskew","extract"):
            selected=[r for r in rows if r["id"]==row and r["mode"]==mode and r["pair"]>=0]
            if not selected:
                continue
            def times(r,label):
                t=r["times"][label]
                return t if mode=="forced-deskew" else t["total"]
            info=dict(id=row,mode=mode,pairs=len(selected),equal=sum(r["equal"] for r in selected))
            for label in ("old","new"):
                wall=[times(r,label)[0] for r in selected]
                cpu=[sum(times(r,label)[1:]) for r in selected]
                info[label]=dict(wall=median(wall),range=[min(wall),max(wall)],cpu=median(cpu))
                if mode=="extract":
                    info[label].update(
                        prep=median([sum(x[0] for x in r["times"][label]["prep"]) for r in selected]),
                        subprocess=median([sum(x[0] for x in r["times"][label]["subprocess"]) for r in selected]),
                        deskew=median([sum(x[0] for x in r["times"][label]["deskew"]) for r in selected]))
            info["paired_ratio"]=median([times(r,"old")[0]/times(r,"new")[0] for r in selected])
            print(json.dumps(info))

if __name__=="__main__":
    if sys.argv[1]=="verify":
        verify(Path(sys.argv[2]))
    elif sys.argv[1]=="summary":
        summary(Path(sys.argv[2]))
