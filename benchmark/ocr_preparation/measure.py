"""Compare original and candidate deskew using pinned local fixtures."""
from __future__ import annotations
import ast
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
from unittest.mock import patch

import numpy as np
from PIL import Image
import pytesseract
from pytesseract import pytesseract as engine
from blindsight import extract
from blindsight.modules import ocr
import candidate

MODULES = ["stats", "ocr", "tables", "colors", "regions", "structure", "shapes", "codes"]

def clock():
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.perf_counter(), time.process_time(), child.ru_utime + child.ru_stime

def elapsed(start):
    return [round(1000*(b-a), 3) for a,b in zip(start,clock())]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def baseline(repo):
    file = Path(repo) / "blindsight/modules/ocr.py"
    tree = ast.parse(file.read_text())
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_deskew_pass")
    scope = vars(ocr).copy()
    exec(compile(ast.Module(body=[node],type_ignores=[]), str(file), "exec"), scope)
    return scope["_deskew_pass"]

def run(case,path,fn):
    calls, prep, deskew, process = [], [], [], []
    read, save, run_tess = pytesseract.image_to_data, engine.save, engine.run_tesseract
    def observe(pil,*args,**kw):
        im = Image.fromarray(pil) if isinstance(pil,np.ndarray) else pil
        calls.append(dict(mode=im.mode,size=list(im.size),format=im.format,
                          pixels=sha(im.tobytes()), config=kw.get("config",""),
                          timeout=kw.get("timeout")))
        return read(pil,*args,**kw)
    @contextmanager
    def timed_save(*args,**kw):
        start = clock()
        with save(*args,**kw) as val:
            prep.append(elapsed(start))
            yield val
    def timed_run(*args,**kw):
        start = clock()
        try:
            return run_tess(*args,**kw)
        finally:
            process.append(elapsed(start))
    def timed_deskew(gray,angle):
        start = clock()
        im, mapper = fn(gray,angle)
        deskew.append(dict(angle=angle,time=elapsed(start)))
        return im,mapper
    with patch.object(ocr,"_deskew_pass",timed_deskew),patch.object(pytesseract,"image_to_data",observe),patch.object(engine,"save",timed_save),patch.object(engine,"run_tesseract",timed_run):
        start = clock()
        d = extract(str(path), modules=MODULES)
        total = elapsed(start)
    d.source = case["id"]
    raw = json.dumps(d.to_json(),sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
    txt = d.to_text().encode()
    data = d.get("ocr").data
    evidence = dict(calls=calls,angles=[i["angle"] for i in deskew],selected=data.get("pass"),
                    found=[word in data.get("text","") for word in case["printed"]],
                    word_count=data.get("word_count"), text_bytes=len(txt),json_bytes=len(raw),
                    text_sha256=sha(txt),json_sha256=sha(raw),
                    available=[(r.name,r.available) for r in d.results])
    return evidence,dict(total=total,prep=prep,subprocess=process,deskew=[d["time"] for d in deskew])

def isolated(gray, fn):
    start=clock()
    im,mapper=fn(gray,9.0)
    timing=elapsed(start)
    evidence=dict(size=list(im.size), pixels=sha(im.tobytes()),
                  mapped=[list(mapper(x,y)) for x,y in ((0.,0.),(13.25,9.5),(100.,100.))])
    return evidence,timing

def main():
    methods=[("old",baseline(sys.argv[1])),("new",candidate._deskew_pass)]
    cases=json.loads(Path(__file__).with_name("cases.json").read_text())
    for case in cases:
        path=Path(sys.argv[2])/(case["id"]+".png")
        assert sha(path.read_bytes())==case["sha256"]
        with Image.open(path) as im:
            gray=ocr._to_gray(im)
        for mode,count in (("forced-deskew",6),("extract",3)):
            for repeat in range(-1,count):
                pair, observations={},{}
                for label,fn in methods if repeat<0 or repeat%2==0 else methods[::-1]:
                    evidence,timing=(isolated(gray,fn) if mode=="forced-deskew" else run(case,path,fn))
                    observations[label]=evidence
                    pair[label]=timing
                equal=observations["old"]==observations["new"]
                print(json.dumps(dict(id=case["id"],mode=mode,pair=repeat,equal=equal,evidence=observations,times=pair)),flush=True)

if __name__=="__main__":
    main()
