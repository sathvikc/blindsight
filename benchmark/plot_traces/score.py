"""Measure exact baseline/candidate outputs against frozen geometry.

Run in the candidate checkout, pointing at a separate baseline checkout.
Only this scorer reads ground truth. Run dev and confirm separately.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE=Path(__file__).parent
REPO=HERE.parent.parent
sys.path.insert(0, str(REPO))
MANIFEST=json.loads((HERE/"manifest.json").read_text())["fixtures"]+json.loads((HERE/"manifest2.json").read_text())["fixtures"]


def hash_text(value):
    return hashlib.sha256(value.encode()).hexdigest()


def baseline(path, checkout):
    code="""import json,sys; from blindsight import extract; from time import perf_counter
p=sys.argv[1]; start=perf_counter(); d=extract(p,modules=['containment','structure','regions','shapes']); duration=(perf_counter()-start)*1000
default=extract(p)
print(json.dumps(dict(data=d.to_json(),text=d.to_text(),default=default.to_json(),default_text=default.to_text(),ms=duration)))"""
    result=subprocess.run([sys.executable,"-c",code,str(path)],cwd=checkout,capture_output=True,text=True,check=True)
    return json.loads(result.stdout)


def run(path, old):
    from blindsight import extract
    from blindsight.context import load_context
    from blindsight.modules import plot_trace
    base=baseline(path,old)
    prior=extract(str(path),modules=["containment","structure","regions","shapes"])
    default=extract(str(path))
    assert base["data"]==prior.to_json() and base["text"]==prior.to_text()
    assert base["default"]==default.to_json() and base["default_text"]==default.to_text()
    times=[]
    for i in range(3):
        start=time.perf_counter()
        d=extract(str(path),modules=["plot_trace"])
        times.append((time.perf_counter()-start)*1000)
    result=d.get("plot_trace")
    assert result.available, result.note
    data=result.data
    ctx=load_context(str(path)); h,w=ctx.gray.shape
    witness_count=0
    if data["trace"]:
        for sample in data["trace"]["samples"]:
            if sample["state"]!="observed": continue
            x,y=int(sample["x"]*w),int(sample["y"]*h)
            assert 0<=x<w and 0<=y<h
            pix=ctx.rgb[y,x]
            assert int(pix.max())-int(pix.min())>=plot_trace._MIN_CHROMA
            a,b=sample["run"]
            assert a<=sample["y"]<b
            witness_count+=1
    normalized=lambda payload:{**payload,"source":path.name}
    txt=lambda value:value.replace(str(path),path.name)
    return dict(data=data, text=txt(d.to_text()), baseline=normalized(base["data"]),
                baseline_ms=base["ms"],candidate_ms=statistics.median(times),witness_count=witness_count,
                prior_text_sha256=hash_text(txt(prior.to_text())),default_text_sha256=hash_text(txt(default.to_text())),
                prior_json_sha256=hash_text(json.dumps(normalized(prior.to_json()),sort_keys=True)),
                default_json_sha256=hash_text(json.dumps(normalized(default.to_json()),sort_keys=True)),
                candidate_bytes=len(d.to_text().encode()))


def score(row,data):
    trace=data["trace"]
    if row["expected"]=="abstain":
        return {"pass":trace is None,"emitted":trace is not None,"reason":data["reason"]}
    if not trace:
        return {"pass":False,"emitted":False,"reason":data["reason"],"matches":0,"missing":19 if row.get("points") else len(row.get("samples",[]))}
    w,h=row["size"];ww,wh=data["working_size"]
    box=np.array(data["corner"]["box"])*[w,h,w,h]
    truth=np.array(row["box"])
    error=np.abs(box-truth)
    tol=np.maximum(np.array([w,h,w,h])*.02,np.array([w/ww,h/wh,w/ww,h/wh])*4)
    box_ok=bool((error<=tol).all())
    pts=trace["samples"]
    details=[]
    # Independent exact artist or original vector path as reference.
    if "points" in row and row["points"]:
        xy=np.array(row["points"]); th=max(4*h/wh,(truth[3]-truth[1])*.03)
        eligible=matches=wrong=missing=gap_wrong=0
        for p in pts:
            x=p["x"]*w
            gap=any(a<=x<c+1 for a,c in row.get("gaps",[]))
            if gap:
                gap_wrong+=int(p["state"]=="observed")
                details.append({"x":round(x,4),"gap":True,"state":p["state"]})
                continue
            if not xy[0,0]<=x<=xy[-1,0]:continue
            eligible+=1
            y=float(np.interp(x,xy[:,0],xy[:,1]))
            if p["state"]!="observed":
                missing+=1
                details.append({"x":round(x,4),"truth_y":round(y,4),"state":p["state"]})
                continue
            e=abs(p["y"]*h-y);ok=e<=th;matches+=int(ok);wrong+=int(not ok)
            details.append({"x":round(x,4),"truth_y":round(y,4),"actual_y":round(p["y"]*h,4),"abs_error_px":round(e,4),"match":bool(ok)})
        passed=box_ok and eligible>0 and matches+wrong>=.75*eligible and matches>=.8*(matches+wrong) and not gap_wrong
        return dict(**{"pass":bool(passed)},emitted=True,box_ok=box_ok,box_error_px=error.tolist(),eligible=eligible,matches=matches,wrong=wrong,missing=missing,gap_wrong=gap_wrong,details=details)
    # Real coarse manual truth, compare nearest fixed sample x.
    th=max(5,(truth[3]-truth[1])*.06)
    matches=wrong=missing=0
    for x,y in row["samples"]:
        p=min(pts,key=lambda p:abs(p["x"]*w-x))
        if abs(p["x"]*w-x)>.015*(truth[2]-truth[0]) or p["state"]!="observed":
            missing+=1
            details.append({"truth_x":x,"truth_y":y,"state":"missing_or_x_mismatch","sample_x":p["x"]*w})
            continue
        e=abs(p["y"]*h-y);ok=e<=th;matches+=int(ok);wrong+=int(not ok)
        details.append({"truth_x":x,"truth_y":y,"sample_x":round(p["x"]*w,4),"sample_y":round(p["y"]*h,4),"abs_error_px":round(e,4),"match":bool(ok)})
    passed=box_ok and matches>=(5 if len(row["samples"])==6 else 7)
    return {"pass":bool(passed),"emitted":True,"box_ok":box_ok,"box_error_px":error.tolist(),"eligible":len(row["samples"]),"matches":matches,"missing":missing,"wrong":wrong,"details":details}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=Path);p.add_argument("baseline",type=Path);p.add_argument("split",choices=["dev","confirm","holdout2"]);p.add_argument("out",type=Path);args=p.parse_args()
    rows=[]
    for row in MANIFEST:
        if row["split"]!=args.split:continue
        path=(REPO/row["file"] if row.get("repo_file") else args.work/row["file"]).resolve()
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row["sha256"]
        result=run(path,args.baseline.resolve())
        result["id"]=row["id"]
        result["score"]=score(row,result["data"])
        rows.append(result)
        print(row["id"],result["score"]["pass"],result["score"].get("matches"),result["score"].get("wrong"),result["data"]["reason"],flush=True)
    args.out.write_text(json.dumps(rows,indent=2)+"\n")
