"""Independent reference sampling and descriptor measurement, with fixed gates."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from PIL import Image

BASE = Path(__file__).parent

def samples(image):
    """Sample original raster at cell centers of a fixed 90 x 90 lattice."""
    raw = np.asarray(image.convert("RGB"), dtype=np.float64)
    h,w=raw.shape[:2]
    ys = np.minimum(h-1, ((np.arange(90)+.5)*h/90).astype(int))
    xs = np.minimum(w-1, ((np.arange(90)+.5)*w/90).astype(int))
    return raw[ys[:,None], xs[None,:]]

def rgb(item):
    code=item["hex"].lstrip("#")
    return np.array([int(code[i:i+2],16) for i in (0,2,4)], dtype=float)

def rms(a,b):
    return np.sqrt(np.mean((a-b)**2,axis=-1))

def read_manifest(folder):
    sources=json.loads((BASE/"sources.json").read_text())
    diagrams=json.loads((BASE/"diagrams.json").read_text())
    for entry in sources+diagrams:
        file=folder/(entry["id"]+(".png" if entry["group"]=="diagram" else ".jpg"))
        if hashlib.sha256(file.read_bytes()).hexdigest()!=entry["sha256"]:
            raise ValueError(f"Hash mismatch for {file.name}")
        yield entry,file

def reference(folder):
    # Physically freeze orientation, sample values and known symbol labels;
    # no descriptor import or calculation at this stage.
    out=[]
    for entry,file in read_manifest(folder):
        with Image.open(file) as im:
            if list(im.size)!=entry["size"]:
                raise ValueError(f"Different dimensions for {file.name}")
            pixels=samples(im)
        out.append({"id":entry["id"],"split":entry["split"],"group":entry["group"],
                    "kind":entry.get("kind","photograph"),"size":entry["size"],
                    "truth":entry.get("truth"),"sample_sha256":
                    hashlib.sha256(pixels.astype(np.uint8).tobytes()).hexdigest()})
    return out

def run(folder, checkout, refs):
    # Only this phase executes the real public extractor.
    sys.path.insert(0,str(checkout.resolve()))
    from blindsight import extract
    import cv2
    cv2.setNumThreads(1)
    ref_by_id={r["id"]:r for r in refs}
    measurements=[]
    for source,file in read_manifest(folder):
        entry=ref_by_id[source["id"]]
        with Image.open(file) as im:
            pixels=samples(im)
        assert hashlib.sha256(pixels.astype(np.uint8).tobytes()).hexdigest()==entry["sample_sha256"]
        t=time.perf_counter()
        d=extract(str(file),modules=["stats","colors","regions","structure","shapes"])
        payload=d.to_dict()
        elapsed=(time.perf_counter()-t)*1000
        mods=payload["modules"]
        st=mods["stats"]["data"]
        col=mods["colors"]["data"]
        shapes=mods["shapes"]["data"]
        w,h=entry["size"]
        orient="landscape" if w>h else "portrait" if h>w else "square"
        # A support proxy, not a test of semantic perceptual color names.
        # 32 RGB per-channel RMS and 10% support were frozen before any output.
        supports=[]
        for i in range(3):
            for j in range(3):
                cell=pixels[i*30:(i+1)*30,j*30:(j+1)*30]
                supports.append(round(float((rms(cell,rgb(col["grid"][i][j]))<=32).mean()),6))
        palette=col["dominant"]
        paldist=np.min(np.stack([rms(pixels,rgb(c)) for c in palette]),axis=0) if palette else np.full((90,90),255)
        obs=Counter((s["shape"],s["position"]) for s in shapes["shapes"])
        truth=Counter(tuple(s) for s in (entry["truth"] or []))
        row={"id":entry["id"],"split":entry["split"],"group":entry["group"],"kind":entry["kind"],
             "resolution_ok":st["resolution"]==f"{w}x{h}", "orientation_ok":st["orientation"]==orient,
             "grid_support":supports, "grid_supported_count":sum(s>=.1 for s in supports),
             "palette_coverage32":round(float((paldist<=32).mean()),6),
             "palette_mean_rms":round(float(paldist.mean()),6),
             "shape_count":shapes["count"],"shapes":shapes["shapes"],
             "shape_hits":sum((obs&truth).values()) if entry["kind"]=="isolated" else None,
             "shape_expected":sum(truth.values()) if entry["kind"]=="isolated" else None,
             "shape_extras":sum((obs-truth).values()) if entry["kind"] in ("isolated","negative") else None,
             "regions":mods["regions"].get("data"),"structure":mods["structure"].get("data"),
             "reported_colors":col,"elapsed_ms":round(elapsed,2)}
        measurements.append(row)
    return measurements

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--freeze",action="store_true")
    parser.add_argument("--checkout",type=Path)
    args=parser.parse_args()
    if args.freeze:
        result=reference(args.folder)
    elif args.checkout is not None:
        refs=json.loads((BASE/"reference.json").read_text())
        result=run(args.folder,args.checkout,refs)
    else:
        parser.error("specify --freeze or --checkout")
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    main()
