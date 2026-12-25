"""Evaluate actual same-pass observations, never substitute reference text."""
from pathlib import Path
import copy,hashlib,itertools,json,statistics,sys,time
from unittest.mock import patch
import cv2,numpy as np
from blindsight import extract
from blindsight.modules import ocr

cv2.setNumThreads(1)
root=Path(sys.argv[1]).resolve();mode=sys.argv[2]
rows=json.loads((Path(__file__).parent/"manifest.json").read_text())
def group_runs(words):
    out=[]
    for key,group in itertools.groupby(words,key=lambda w:w["line"]):
        ws=list(group);out.append(dict(text=" ".join(w["text"] for w in ws),
            x0=min(w["left"] for w in ws),y0=min(w["top"] for w in ws),
            x1=max(w["left"]+w["width"] for w in ws),y1=max(w["top"]+w["height"] for w in ws),key=list(key)))
    return out
def normal_boxes(records,w,h):
    return [dict(text=r["text"],x0=round(r["left"]/w,3),y0=round(r["top"]/h,3),
                 x1=round(r["right"]/w,3),y1=round(r["bottom"]/h,3)) for r in records]
def independent_boxes(records,w,h):
    return [dict(text=r["text"],x0=round(r["x0"]/w,3),y0=round(r["y0"]/h,3),x1=round(r["x1"]/w,3),y1=round(r["y1"]/h,3)) for r in records]
def rank(box,regions):
    x0,y0,x1,y1=box
    corners=[(x0,y0),(x0,y1),(x1,y0),(x1,y1)]
    ranks=[i for i,p in enumerate(regions) if all(cv2.pointPolygonTest(p,q,False)>=0 for q in corners)]
    return ranks[0] if len(ranks)==1 else None
def score(sequence):
    seq=[x for x in sequence if x is not None]
    pairs=sum(a!=b for i,a in enumerate(seq) for b in seq[i+1:])
    inv=sum(a>b for i,a in enumerate(seq) for b in seq[i+1:])
    return dict(graded=len(seq),pairs=pairs,inversions=inv,accuracy=1-inv/pairs if pairs else None,transitions=[x for i,x in enumerate(seq) if not i or x!=seq[i-1]])
def line_score(lines,regions):
    return score([rank([x["x0"],x["y0"],x["x1"],x["y1"]],regions) for x in lines])
def grouping(records):
    result=[]
    for block,startgroup in itertools.groupby(enumerate(records),key=lambda r:r[1]["key"][0]):
        entries=list(startgroup);start=entries[0][0];end=entries[-1][0]+1
        paras=[]
        for pid,pg in itertools.groupby(entries,key=lambda r:r[1]["key"][1]):
            p=list(pg);paras.append(dict(paragraph_id=pid,line_range=[p[0][0],p[-1][0]+1]))
        result.append(dict(block_id=block,line_range=[start,end],paragraphs=paras))
    return result
def paragraph_text(records):
    out=[]
    for _,rs in itertools.groupby(records,key=lambda r:r["key"][:2]):out.append([r["text"] for r in rs])
    return out
def hash_json(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
for row in rows:
    p=root/row["file"]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==row["image_sha256"]
    original=ocr._order_lines;native_call=ocr._extract_words
    capture=[];calls=[]
    def ordering(words,*args,**kwargs):
        capture.append(copy.deepcopy(words))
        return original(words,*args,**kwargs)
    def calling(*args,**kwargs):
        calls.append(1)
        return native_call(*args,**kwargs)
    opts=dict(modules=["ocr"],ocr_word_limit=2000,ocr_word_extents=True)
    if mode=="engine":opts["ocr_order"]="engine"
    with patch.object(ocr,"_order_lines",ordering),patch.object(ocr,"_extract_words",calling):
        d=extract(str(p),**opts)
    r=d.get("ocr")
    rec=dict(id=row["id"],kind=row["kind"],family=row["family"],available=r.available,ocr_calls=len(calls))
    if not r.available:
        rec["note"]=r.note
        print(json.dumps(rec),flush=True);continue
    data=r.data
    rec.update(word_count=data["word_count"],line_count=len(data["lines"]),truncated=data["word_boxes_truncated"],pass_=data["pass"],confidence=data["confidence"],ocr_hash=hash_json(data))
    if not data["word_count"]:
        rec["empty"]=True
        if mode=="engine":
            assert data["reading_order"]==dict(mode="engine",human_order_verified=False,blocks=[])
        print(json.dumps(rec),flush=True);continue
    assert capture and all(x==capture[0] for x in capture)
    words=capture[0];w,h=d.width,d.height
    rec["winning_observations_sha256"]=hash_json(words)
    expected=group_runs(words);eng=independent_boxes(expected,w,h)
    spatial_records=original(words)
    spatial=normal_boxes(spatial_records,w,h)
    topdown=sorted(spatial,key=lambda a:(a["y0"],a["x0"]))
    regions=[np.asarray(x,np.float32) for x in row["regions"]]
    rec.update(spatial=line_score(spatial,regions),topdown=line_score(topdown,regions),engine_expected=line_score(eng,regions),
               raw_word=score([rank(x["bbox"],regions) if x["within_image"] else None for x in data["word_extents"]]),
               anchor_hits={a:a in " ".join(" ".join(w["text"] for w in words).split()) for a in row["anchors"]},
               engine_lines=len(eng),spatial_lines=len(spatial),recognized_word_tokens=len(words))
    # A compact hash receipt for actual default-compatible data, not a
    # fabricated default extraction: replace only explicitly ordered fields.
    equivalent=copy.deepcopy(data)
    if mode=="engine":
        assert data["line_boxes"]==eng
        assert data["lines"]==[r["text"] for r in expected]
        assert data["text"]==" ".join(w["text"] for w in words)
        assert data["paragraphs"]==paragraph_text(expected)
        assert data["reading_order"]==dict(mode="engine",human_order_verified=False,blocks=grouping(expected))
        rec["engine_actual"]=line_score(data["line_boxes"],regions)
        rec["engine_groups_exact"]=True
        equivalent.pop("reading_order")
        equivalent["line_boxes"]=spatial
        equivalent["lines"]=[r["text"] for r in spatial_records]
        equivalent["paragraphs"]=ocr._paragraphs(spatial_records)
        equivalent["text"]=" ".join(equivalent["lines"])
        # Measure only actual line grouping work, not Tesseract latency.
        times={}
        for order in ("spatial","engine"):
            ticks=[]
            for _ in range(7):
                t=time.perf_counter();original(words,order=order);ticks.append(time.perf_counter()-t)
            times[order]=statistics.median(ticks)
        rec["grouping_seconds"]=times
    else:
        assert data["line_boxes"]==spatial
    rec["default_compatible_hash"]=hash_json(equivalent)
    print(json.dumps(rec,ensure_ascii=False),flush=True)
