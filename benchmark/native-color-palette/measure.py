"""Read-only exact RGB inventory prototype versus actual existing approximate palette."""
from pathlib import Path
import hashlib,json,statistics,time
import numpy as np,cv2
from PIL import Image
from blindsight import extract,measure_color_regions_batch
from blindsight import color_regions as native
from blindsight.crop_extraction import SourceError
import oracle as scalar

cv2.setNumThreads(1)
f=json.loads(Path("freeze.json").read_text());o=json.loads(Path("oracle.json").read_text())
assert o["freeze_sha256"]==hashlib.sha256(Path("freeze.json").read_bytes()).hexdigest()
def compact(x):return len(json.dumps(x,ensure_ascii=False,separators=(",",":")).encode())
def file(p):return Path("rasters",p["source"]+".png")
def crop(p):w,h=f["rasters"][str(file(p))]["size"];return tuple(v/d for v,d in zip(p["box"],(w,h,w,h)))
def histogram_numpy(rgb,limit):
    a=rgb[:,:,0].astype(np.uint32);a<<=16
    a|=rgb[:,:,1].astype(np.uint32)<<8;a|=rgb[:,:,2].astype(np.uint32)
    colors,counts=np.unique(a,return_counts=True);k=min(limit,len(colors))
    if len(colors)<=k:idx=np.arange(len(colors))
    else:
        cutoff=np.partition(counts,-k)[-k];hot=np.flatnonzero(counts>cutoff)
        remaining=k-len(hot);parts=[hot]
        for start in range(0,len(counts),65536):
            same=np.flatnonzero(counts[start:start+65536]==cutoff)
            take=min(remaining,len(same));parts.append(same[:take]+start);remaining-=take
            if not remaining:break
        idx=np.concatenate(parts)
    idx=idx[np.lexsort((colors[idx],-counts[idx]))]
    return {"measured_pixels":int(a.size),"distinct_colors":len(colors),"colors":[{"color":f"#{int(colors[i]):06x}","pixels":int(counts[i])} for i in idx],
            "omitted_colors":len(colors)-len(idx),"omitted_pixels":int(a.size-int(counts[idx].sum()))}
def direct(p):
    with Image.open(file(p)) as im:
        rgba=im.convert("RGBA");visual=Image.new("RGB",rgba.size,"white");visual.paste(rgba,mask=rgba.getchannel("A"));rgb=np.asarray(visual)
    x,y,X,Y=p["box"];return histogram_numpy(rgb[y:Y,x:X],p["limit"])
def prototype(p):
    size,rgb,reason,resolved=native._load_native_rgb(file(p),preflight=lambda w,h:native._crop_box(crop(p),w,h))
    assert not reason and list(resolved)==p["box"]
    x,y,X,Y=resolved
    return {"status":"measured","color_space":"decoded-rgb8","alpha_canvas":"#ffffff","coordinate_frame":"decoded-image-pixel-edges",
            "exif_applied":False,"image_size":list(size),"region":{"box_pixels":list(resolved)},"limit":p["limit"],
            **histogram_numpy(rgb[y:Y,x:X],p["limit"])}
def old(p):
    try:d=extract(file(p).as_posix(),modules=["colors","regions","indexed_color"],crop=crop(p)).to_json()
    except (ValueError,SourceError) as exc:return {"status":"unavailable","reason":str(exc)},set()
    assert d["region"]["box_pixels"]==p["box"]
    allcodes=set()
    m=d["modules"]
    if m["colors"]["available"]:
        c=m["colors"]["data"];allcodes.update(x["hex"].lower() for x in c["dominant"]+c["accent"])
        allcodes.update(x["hex"].lower() for row in c["grid"] for x in row)
    if m["regions"]["available"]:allcodes.update(x["hex"].lower() for x in m["regions"]["data"]["regions"])
    if m["indexed_color"]["available"]:allcodes.update(x["hex"].lower() for x in m["indexed_color"]["data"]["palette"])
    return d,allcodes
def downstream(p,allcodes,hist):
    # Color batches have at most eight queries and eight million measured pixels.
    x,y,X,Y=p["box"];area=(X-x)*(Y-y);cap=min(8,8000000//area)
    out={};codes=sorted(allcodes)
    for i in range(0,len(codes),cap):
        qs=[{"color":c,"crop":crop(p)} for c in codes[i:i+cap]]
        r=measure_color_regions_batch(file(p),qs)
        for a in r["results"]:
            assert a["region"]["box_pixels"]==p["box"] and a["matched_pixels"]==hist[tuple(bytes.fromhex(a["color"][1:]))]
            out[a["color"]]=a["matched_pixels"]
    return out
def time_rounds(p):
    methods={"old_A1":old,"old_A2":old,"prototype":prototype,"direct":direct};out={k:[] for k in methods};order=tuple(methods)
    for fn in methods.values():fn(p)
    for i in range(5):
        for k in order[i%4:]+order[:i%4]:
            t=time.perf_counter_ns();methods[k](p);out[k].append((time.perf_counter_ns()-t)/1e6)
    return {"rounds_ms":out,"median_ms":{k:statistics.median(v) for k,v in out.items()}}
out={};cache={}
for p in f["plans"]:
    id=p["id"];truth=o["plans"][id];expected={k:truth[k] for k in ("measured_pixels","distinct_colors","colors","omitted_colors","omitted_pixels")}
    prior,codes=old(p);candidate=prototype(p);simple=direct(p)
    assert {k:candidate[k] for k in expected}==expected and simple==expected
    if p["source"] not in cache:cache[p["source"]]=scalar.decode(p["source"])
    hist=scalar.histogram(*cache[p["source"]],p["box"])
    assert scalar.result(hist,p)==truth
    found={x["color"] for x in candidate["colors"]};target={c for c,n in truth["targets"].items() if n>0}
    absent=[c for c in sorted(codes) if not hist[tuple(bytes.fromhex(c[1:]))]]
    # Verify actual downstream tool for all known article/chart targets and all baseline guesses.
    nd=downstream(p,(codes|found|set(p["targets"])),hist) if p["kind"]=="real" else {}
    row={"observed_targets":sorted(target),"declared_unobserved":sorted(set(p["targets"])-target),
         "old_exact_targets":sorted(codes&target),"new_exact_targets":sorted(found&target),
         "old_hex_union":sorted(codes),"old_hex_absent_as_exact":absent,
         "new_list":candidate,"old_compact_bytes":compact(prior),"new_compact_bytes":compact(candidate),
         "downstream_count_witness":nd,"oracle_exact":True,"old_status":prior.get("status","measured")}
    if id in ("bootstrap-solid-row","pico-outline-row","stacked-legend","swatches-top32","photo","dither"):
        row["timing"]=time_rounds(p)
    out[id]=row;Path("results.json").write_text(json.dumps(out,separators=(",",":"))+"\n")
    print(id,"targets",len(target),"old",len(codes&target),"new",len(found&target),"prior guessed absent",len(absent),"bytes",row["old_compact_bytes"],row["new_compact_bytes"],flush=True)
unsupported={}
for name,sha in f["unsupported"].items():
    path=Path("rasters",name);assert hashlib.sha256(path.read_bytes()).hexdigest()==sha
    size,rgb,reason,_=native._load_native_rgb(path);assert reason is not None and rgb is None
    unsupported[name]={"reason":reason,"image_size":list(size) if size else None}
Path("unsupported-receipt.json").write_text(json.dumps(unsupported,indent=2)+"\n")
