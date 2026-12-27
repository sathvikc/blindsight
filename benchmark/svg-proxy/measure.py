"""Existing raster evidence versus frozen independent masks and text witnesses."""
from pathlib import Path
import gzip,json,re,sys,time,subprocess
from itertools import combinations
from PIL import Image
import numpy as np
from blindsight import extract,measure_color_regions
from freeze import digest,rgba_and_mask
HERE=Path(__file__).parent
def contains(text,phrase):
    # Exact case-insensitive tokens and normalized whitespace; no OCR repairs.
    return bool(re.search(r"(?<!\w)"+re.escape(" ".join(phrase.casefold().split()))+r"(?!\w)"," ".join(text.casefold().split())))
def main():
    originals,folder=map(Path,sys.argv[1:3])
    frozen=json.load(gzip.open(HERE/"frozen.json.gz","rt"));labels=json.loads((HERE/"labels.json").read_text())
    sources=json.loads((HERE/"sources.json").read_text());rows=[];refusals=[]
    for s in sources:
        p=originals/s["file"];assert digest(p.read_bytes())==s["sha256"]
        try:extract(str(p),modules=["stats"])
        except (OSError,ValueError) as e:refusals.append({"file":s["file"],"python":type(e).__name__})
        else:raise AssertionError("unexpected direct SVG support")
    for r in frozen["rasters"]:
        p=folder/r["raster"];assert digest(p.read_bytes())==r["png_sha256"]
        truth,rgb=rgba_and_mask(p,r["color"],r["tolerance"])
        assert all(r[k]==v for k,v in truth.items())
        start=time.perf_counter()
        c=measure_color_regions(str(p),r["color"],tolerance=r["tolerance"],min_pixels=4)
        elapsed=(time.perf_counter()-start)*1000
        assert c["matched_pixels"]==truth["matched_pixels"]
        assert c["components"]==truth["components"] and c["eligible_components"]==truth["eligible_components"]
        if len(truth["boxes"])>128:assert c["status"]=="component_cap" and not c["regions"]
        else:assert c["regions_complete"] and [{k:x[k] for k in ("box_pixels","pixels")} for x in c["regions"]]==truth["boxes"]
        modules=["stats","colors","regions","indexed_color","ocr"]
        d=extract(str(p),modules=modules)
        ocr=d.get("ocr")
        text=ocr.data.get("text","") if ocr.available else ""
        expected=labels.get(r["file"])
        output={"raster":r["raster"],"measurement_ms":round(elapsed,3),"query":c,
                "descriptor_compact_bytes":len(json.dumps(d.to_json(),separators=(",",":")).encode()),
                "ocr_text":text,"ocr_available":ocr.available}
        if expected:output.update(visible_hits={x:contains(text,x) for x in expected["present"]},
                                  hidden_false_hits={x:contains(text,x) for x in expected["absent"]})
        rows.append(output)
    comparisons=[]
    for name in set(x["file"] for x in frozen["rasters"]):
        for width in (480,960):
            a,b=[x for x in frozen["rasters"] if x["file"]==name and x["width"]==width]
            aa=rgba_and_mask(folder/a["raster"],a["color"],a["tolerance"])[1]
            bb=rgba_and_mask(folder/b["raster"],b["color"],b["tolerance"])[1]
            if aa.shape!=bb.shape:comparisons.append({"file":name,"width":width,"same_size":False});continue
            delta=np.abs(aa.astype(np.int16)-bb.astype(np.int16))
            comparisons.append({"file":name,"width":width,"same_size":True,"different_rgb_pixels":int(np.any(delta!=0,axis=2).sum()),
                                "total_pixels":int(aa.shape[0]*aa.shape[1]),"mae":round(float(delta.mean()),6)})
    print(json.dumps({"rows":rows,"direct_svg_refusals":refusals,"renderer_comparisons":sorted(comparisons,key=lambda x:(x["file"],x["width"]))},indent=2))
if __name__=="__main__":main()
