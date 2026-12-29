"""Research-only decode-once comparison; does not modify or expose runtime APIs."""
from __future__ import annotations
import argparse,hashlib,json,os,resource,statistics,subprocess,sys,time
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from scipy.ndimage import label,find_objects
from blindsight import measure_color_regions
from blindsight.color_regions import (_options,_abstain,_measure,_MAX_SOURCE_BYTES,_MAX_SIDE,_MAX_PIXELS,_FORMATS)
from blindsight.animation import animation_abstention_reason
from blindsight.context import gray16_png_rgb,has_alpha_data,load_measured_source,visual_rgba
from blindsight.crop_extraction import validate_crop,resolve_crop_box,SourceError

MAX_QUERIES=8
MAX_WORK=8_000_000
cv2.setNumThreads(1)
freeze=json.load(open("freeze.json"))
assert hashlib.sha256(Path("freeze.json").read_bytes()).hexdigest()=="2ea535c95d72235d4a9d886b9af1e9f2bffe379d7784d0c4764f64bf48093bbe"

def repeated(source,queries):
    return [measure_color_regions(source,**q) for q in queries]

def decode_once(source,queries):
    # Research witness only: reuse the exact current decode policy and _measure
    # function. A production refactor would share this loader, not duplicate it.
    if not 1<=len(queries)<=MAX_QUERIES:raise ValueError("invalid query count")
    plans=[]
    for q in queries:
        color,channels=_options(q["color"],q["tolerance"],q["min_pixels"])
        crop=validate_crop(q["crop"]) if q["crop"] is not None else None
        base={"color":color,"tolerance":q["tolerance"],"min_pixels":q["min_pixels"],"connectivity":8,
              "color_space":"decoded-rgb8","alpha_canvas":"#ffffff","coordinate_frame":"decoded-image-pixel-edges",
              "exif_applied":False,"image_size":None}
        plans.append((base,channels,crop))
    def abstain(reason):
        return [{**base,**_abstain(reason)} for base,_,_ in plans]
    file=Path(source)
    if not file.is_file():
        if not file.exists():raise FileNotFoundError(file)
        raise ValueError("source must be an existing regular local image file")
    if file.stat().st_size>_MAX_SOURCE_BYTES:return abstain("source_bytes_cap")
    with Image.open(file) as im:
        w,h=im.size
        for base,_,_ in plans:base["image_size"]=[w,h]
        if im.format not in _FORMATS:return abstain("unsupported_format")
        if max(w,h)>_MAX_SIDE or w*h>_MAX_PIXELS:return abstain("input_cap")
        reason=animation_abstention_reason(im)
        if reason is not None:return abstain(reason)
        boxes=[]
        for _,_,crop in plans:
            try:box=resolve_crop_box(crop,w,h,min_side=1) if crop is not None else (0,0,w,h)
            except SourceError as exc:raise ValueError(str(exc)) from None
            boxes.append(box)
        if sum((x1-x0)*(y1-y0) for x0,y0,x1,y1 in boxes)>MAX_WORK:
            raise ValueError("aggregate measured pixels exceed bounded study limit")
        gray_key,_,frame_scope=load_measured_source(im,coordinate_frame="native")
        if frame_scope is not None:return abstain("animated_image")
        if im.size!=(w,h):return abstain("decoded_size_changed")
        if has_alpha_data(im):
            rgba=visual_rgba(im,gray_key)
            visual=Image.new("RGB",im.size,"white")
            visual.paste(rgba,mask=rgba.getchannel("A"))
        else:
            visual=gray16_png_rgb(im)
            if visual is None:visual=im.convert("RGB")
        rgb=np.asarray(visual)
        out=[]
        for (base,channels,crop),box in zip(plans,boxes):
            x0,y0,x1,y1=box
            if crop is not None:
                base["image_size"]=[x1-x0,y1-y0]
                base["coordinate_frame"]="crop-local-decoded-image-pixel-edges"
                base["region"]={"original_width":w,"original_height":h,"box_pixels":list(box)}
            data=_measure(rgb[y0:y1,x0:x1],channels,base["tolerance"],base["min_pixels"])
            out.append({**base,**data})
        return out

def independent_visual(path):
    with Image.open(path) as im:
        if path=="gray16.png":
            samples=np.asarray(im,dtype=np.uint32)
            gray=((samples+128)//257).astype(np.uint8)
            return np.repeat(gray[:,:,None],3,axis=2)
        if path in ("alpha.png","palette.png"):
            rgba=np.array(im.convert("RGBA"),dtype=np.uint32);alpha=rgba[:,:,3:]
            return ((rgba[:,:,:3]*alpha+255*(255-alpha)+127)//255).astype(np.uint8)
        return np.array(im.convert("RGB"))

def oracle(case,results):
    if all(r["status"]=="abstain" for r in results):return []
    rgb=independent_visual(case["source"])
    records=[]
    for q,measured in zip(case["queries"],results):
        h,w=rgb.shape[:2]
        if q["crop"] is not None:
            x0,y0,x1,y1=[round(v*s) for v,s in zip(q["crop"],(w,h,w,h))]
            visual=rgb[y0:y1,x0:x1]
            assert measured["region"]["box_pixels"]==[x0,y0,x1,y1]
        else:visual=rgb
        h,w=visual.shape[:2]
        c=np.array([int(q["color"][i:i+2],16) for i in (1,3,5)],dtype=np.int16)
        mask=np.all(np.abs(visual.astype(np.int16)-c)<=q["tolerance"],axis=2)
        labels,n=label(mask,structure=np.ones((3,3),int))
        counts=np.bincount(labels.ravel(),minlength=n+1);eligible=[i for i in range(1,n+1) if counts[i]>=q["min_pixels"]]
        regions=[]
        if len(eligible)<=128:
            objects=find_objects(labels)
            for i in eligible:
                y,x=objects[i-1]
                regions.append(dict(box_pixels=[x.start,y.start,x.stop,y.stop],pixels=int(counts[i]),bbox=[x.start/w,y.start/h,x.stop/w,y.stop/h]))
            regions.sort(key=lambda r:(r["box_pixels"][1],r["box_pixels"][0],r["box_pixels"][3],r["box_pixels"][2],r["pixels"]))
        assert measured["matched_pixels"]==int(mask.sum()) and measured["matched_fraction"]==int(mask.sum())/(w*h)
        assert measured["components"]==n and measured["eligible_components"]==len(eligible)
        assert measured["regions_complete"]==(len(eligible)<=128) and measured["regions"]==regions
        records.append(dict(pixels=int(mask.sum()),components=n,eligible=len(eligible),regions_complete=len(eligible)<=128))
    return records

def timing(case,queries):
    funcs={"A1":repeated,"A2":repeated,"B":decode_once}
    for f in funcs.values():f(case["source"],queries)
    outcomes={k:[] for k in funcs}
    order=list(funcs.keys())
    for i in range(9):
        for k in order[i%3:]+order[:i%3]:
            start=time.perf_counter_ns();funcs[k](case["source"],queries)
            outcomes[k].append((time.perf_counter_ns()-start)/1e6)
    return dict(samples_ms=outcomes,median_ms={k:statistics.median(v) for k,v in outcomes.items()})

def rss(case,method):
    out=subprocess.run([sys.executable,__file__,"--rss",case["id"],method],text=True,capture_output=True,check=True)
    return int(out.stdout.strip())

def exceptions():
    q=freeze["cases"][0]["queries"][0]
    for name,fn in [
        ("count",lambda:decode_once("missing.png",[q]*9)),
        ("all_options",lambda:decode_once("missing.png",[q,{**q,"tolerance":False}])),
        ("aggregate",lambda:decode_once("dust.png",[q]*8)),
    ]:
        try:fn()
        except ValueError as e:print(name,str(e),flush=True)
        else:raise AssertionError(name)

def main():
    for name,expected in freeze["file_sha256"].items():
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==expected,name
    proof=[];timings=[]
    for case in freeze["cases"]+freeze["controls"]:
        a=repeated(case["source"],case["queries"]);b=decode_once(case["source"],case["queries"])
        assert a==b,case["id"]
        truth=oracle(case,a)
        proof.append(dict(id=case["id"],source=case["source"],results=a,independent=truth))
        print(case["id"],len(a),"exact",flush=True)
    exceptions()
    Path("proof.json").write_text(json.dumps(proof,indent=2)+"\n")
    for case in freeze["cases"]:
        result=dict(id=case["id"],multi=timing(case,case["queries"]),single=timing(case,case["queries"][:1]),
                    peak_rss_kib={mode:rss(case,mode) for mode in ("A","B")})
        timings.append(result)
        print(case["id"],result["multi"]["median_ms"],result["single"]["median_ms"],result["peak_rss_kib"],flush=True)
    Path("timings.json").write_text(json.dumps(timings,indent=2)+"\n")

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--rss",nargs=2);args=parser.parse_args()
    if args.rss:
        id,mode=args.rss;case=next(c for c in freeze["cases"] if c["id"]==id)
        (repeated if mode=="A" else decode_once)(case["source"],case["queries"])
        print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    else:main()
