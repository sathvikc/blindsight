"""Measure installed or checkout runtime against frozen TIFF pixel truth."""
from pathlib import Path
import json,sys,tempfile,hashlib,time
import numpy as np,tifffile
from PIL import Image,__version__ as pillow
from blindsight import extract,measure_color_regions
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source
from freeze import orientation,proxy,array_hash,digest
HERE=Path(__file__).parent
MODULES=["stats","colors","structure","indexed_color"]
CROP=(.125,.2,.875,.8)
def stable(x):return digest(json.dumps(x,sort_keys=True,separators=(",",":")).encode())
def run(fn):
    try:return {"result":fn()}
    except (ValueError,OSError,EOFError,RuntimeError,KeyError,TypeError,SyntaxError) as e:return {"error":type(e).__name__,"message":str(e)}
def descriptor(path,**opts):
    v=extract(str(path),modules=MODULES,**opts).to_json()
    return {"module_hash":stable(v["modules"]),"source":{k:v[k] for k in v if k not in ("modules","source")},"module_bytes":len(json.dumps(v["modules"],separators=(",",":")).encode())}
def main():
    original,controls=map(Path,sys.argv[1:3])
    rows=[]
    for row in json.loads((HERE/"frozen.json").read_text())["cases"]:
        p=(original if row["root"]=="original" else controls)/row["file"]
        assert digest(p.read_bytes())==row["sha256"]
        rec={"name":row["name"],"positive":row["positive"]}
        ref=None
        if row["positive"]:
            with tifffile.TiffFile(p) as t:
                raw=t.pages[0].asarray()
                assert array_hash(raw.astype("<u2"))==row["sample_sha256"]
                mapped=orientation(raw,row["orientation"])
                ref=proxy(mapped)
                assert array_hash(ref)==row["expected_native_sha256"]
        def ctx_measure():
            start=time.perf_counter()
            c=load_context(str(p),composite_alpha=True)
            try:
                im=np.asarray(c.visual_pil.convert("RGB"))
                o={"size":[c.width,c.height],"mode":c.pil.mode,"native_sha256":array_hash(im),
                   "working_sha256":array_hash(c.rgb),"orientation":c.source_orientation,
                   "gray_codes":len(np.unique(im[...,0])),"white_pixels":int(np.all(im==255,axis=2).sum())}
                if ref is not None:
                    o["retained_samples_exact"]=bool(np.array_equal(np.asarray(c.pil),mapped))
                    o["native_exact"]=bool(np.array_equal(im,ref))
                    oracle=Image.fromarray(ref)
                    if max(oracle.size)>1600:
                        oracle=oracle.resize(tuple(max(1,round(n*1600/max(oracle.size))) for n in oracle.size),Image.Resampling.LANCZOS)
                    o["working_exact"]=bool(np.array_equal(c.rgb,np.asarray(oracle)))
                return o
            finally:
                c.pil.close()
                rec["context_ms"]=round((time.perf_counter()-start)*1000,3)
        rec["context"]=run(ctx_measure)
        def pairwise():
            c=load_context(str(p))
            try:return {"working_sha256":array_hash(c.rgb),"size":[c.width,c.height]}
            finally:c.pil.close()
        rec["legacy_pairwise_decode"]=run(pairwise)
        rec["descriptor"]=run(lambda:descriptor(p))
        rec["page_zero"]=run(lambda:descriptor(p,page_index=0))
        rec["icc"]=run(lambda:descriptor(p,color_mode="icc-srgb"))
        rec["color_query"]=run(lambda:measure_color_regions(str(p),"#808080"))
        if ref is not None:
            with tempfile.TemporaryDirectory() as temp:
                f=Path(temp)/"proxy.png";Image.fromarray(ref).save(f)
                rec["oracle_descriptor"]=descriptor(f)
                for frame in ("native","display"):
                    rec[frame+"_overview"]=run(lambda:descriptor(p,coordinate_frame=frame))
                    if min(ref.shape[:2])<4:continue
                    w,h=ref.shape[1],ref.shape[0];box=tuple(round(v*n) for v,n in zip(CROP,(w,h,w,h)))
                    Image.fromarray(ref).crop(box).save(f)
                    exp=descriptor(f)
                    def crop():
                        d=_extract_from_source(str(p),modules=MODULES,crop=CROP,coordinate_frame=frame)
                        return {"box":d.region,"module_hash":stable(d.to_json()["modules"])}
                    rec[frame+"_crop"]=run(crop)
                    rec[frame+"_crop_oracle"]={"box":list(box),"module_hash":exp["module_hash"]}
        rows.append(rec)
    print(json.dumps({"pillow":pillow,"rows":rows},indent=2))
if __name__=="__main__":main()
