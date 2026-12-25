"""Actual installed defaults and non-OCR module parity."""
from pathlib import Path
import hashlib,json,sys
import cv2
from blindsight import extract
from blindsight.modules import REGISTRY

cv2.setNumThreads(1)
root=Path(sys.argv[1]).resolve();mode=sys.argv[2];repo=Path(__file__).parents[2]
def digest(data):
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def snap(d):
    data=d.to_json();data.pop("source")
    return data
paths=[(p.stem,p,False) for p in sorted((repo/"examples/images").glob("*")) if p.suffix.lower() in (".png",".jpg",".jpeg")]
for r in json.loads((Path(__file__).parent/"manifest.json").read_text()):
    if r["kind"]=="positive" or r["id"] in ("wiki-sidebar","drawn-staggered"):
        paths.append((r["id"],root/r["file"],True))
names=[m.NAME for m in REGISTRY]
for id,p,all_modules in paths:
    opts=dict(modules=names,ocr_word_extents=True,ocr_word_limit=2000) if all_modules else {}
    a=extract(str(p),**opts);d=snap(a)
    record=dict(id=id,default_json_hash=digest(d),default_text_hash=hashlib.sha256(a.to_text().encode()).hexdigest(),module_hashes={k:digest(v) for k,v in d["modules"].items()})
    if mode=="new" and all_modules:
        engine=snap(extract(str(p),ocr_order="engine",**opts))
        assert d.keys()==engine.keys()
        for k in d.keys()-{"modules"}:assert d[k]==engine[k],(id,k)
        assert d["modules"].keys()==engine["modules"].keys()
        for k in d["modules"].keys()-{"ocr"}:assert d["modules"][k]==engine["modules"][k],(id,k)
        old,new=d["modules"]["ocr"],engine["modules"]["ocr"]
        assert old["available"]==new["available"]
        if old["available"]:
            for k in old["data"].keys()-{"text","lines","paragraphs","line_boxes"}:
                assert old["data"][k]==new["data"][k],(id,k)
        record.update(non_ocr_exact=True,non_ocr_count=len(d["modules"])-1,layout_links=len(d["modules"].get("layout",{}).get("data",{}).get("links",[])),
                      default_json_bytes=len(json.dumps(d,ensure_ascii=False).encode()),engine_json_bytes=len(json.dumps(engine,ensure_ascii=False).encode()))
    print(json.dumps(record),flush=True)
