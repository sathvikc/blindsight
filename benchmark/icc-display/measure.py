"""Compare the fixed ICC conversion with the existing decoded visual policy."""
from __future__ import annotations
from pathlib import Path
from io import BytesIO
from time import perf_counter
import gzip,hashlib,json,sys
import numpy as np
from PIL import Image,ImageCms,features
from blindsight.context import has_alpha_data,load_visual_source,visual_rgba

raw,controls,reference_path=map(Path,sys.argv[1:4])
freeze_path=Path(__file__).with_name("freeze.json")
freeze=json.loads(freeze_path.read_text())
ref=json.loads(gzip.decompress(reference_path.read_bytes()))
sha=lambda b:hashlib.sha256(b).hexdigest()
assert ref["freeze_sha256"]==sha(freeze_path.read_bytes())
by_ref={r["id"]:r for r in ref["records"]}
def err(a,b):
    d=np.abs(np.asarray(a,dtype=np.int16)-np.asarray(b,dtype=np.int16));m=d.max(axis=1)
    return {"mean_channel_error":float(d.mean()),"p95_max_channel_error":float(np.percentile(m,95)),
            "max_channel_error":int(m.max()),"fraction_max_error_gt5":float((m>5).mean())}
def sample(im,pts):
    p=im.load();return [list(p[x,y]) for x,y in pts]
def matte(rgba):
    base=Image.new("RGB",rgba.size,"white")
    base.paste(rgba,mask=rgba.getchannel("A"))
    return base

def source_view(im,gray_key):
    alpha=None
    if has_alpha_data(im):
        rgba=visual_rgba(im,gray_key)
        alpha=rgba.getchannel("A")
        native=matte(rgba)
    else:native=im.convert("RGB")
    return native,alpha

def convert(im,gray_key):
    profile=ImageCms.ImageCmsProfile(BytesIO(im.info["icc_profile"]))
    mode={"RGB ":"RGB","GRAY":"L","CMYK":"CMYK"}[profile.profile.xcolor_space]
    base=im.convert(mode)
    dst=ImageCms.createProfile("sRGB")
    rgb=ImageCms.profileToProfile(base,profile,dst,renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,outputMode="RGB")
    if has_alpha_data(im):
        rgba=visual_rgba(im,gray_key)
        rgb.putalpha(rgba.getchannel("A"));rgb=matte(rgb)
    return rgb

out={"freeze_sha256":sha(freeze_path.read_bytes()),"reference_sha256":sha(reference_path.read_bytes()),
     "pillow_lcms":features.version("littlecms2"),"records":[]}
for c in freeze["cases"]:
    if c["id"] not in by_ref or c["kind"]=="literal-reference":continue
    f=(raw if c["directory"]=="source" else controls)/c["file"];assert sha(f.read_bytes())==c["sha256"]
    r=by_ref[c["id"]];pts=r["sample_coordinates"]
    with Image.open(f) as im:
        key=load_visual_source(im)
        began=perf_counter();native,alpha=source_view(im,key);base_ms=1000*(perf_counter()-began)
        base=sample(native,pts)
        began=perf_counter();converted=convert(im,key);candidate_ms=1000*(perf_counter()-began)
        actual=sample(converted,pts)
        rec={"id":c["id"],"kind":c["kind"],"source_family":c.get("source_family"),"size":c["size"],
             "decoded_vs_browser":err(base,r["browser"]),"converted_vs_browser":err(actual,r["browser"]),
             "decoded_vs_imagemagick":err(base,r["imagemagick"]),"converted_vs_imagemagick":err(actual,r["imagemagick"]),
             "browser_vs_imagemagick":err(r["browser"],r["imagemagick"]),
             "decoded_samples":base,"converted_samples":actual,"decoded_ms":base_ms,"icc_ms":candidate_ms}
        if c["id"]=="wpt-swap":
            literal=by_ref["wpt-srgb-reference"]
            assert literal["sample_coordinates"]==pts
            rec["wpt_literal_error"]=err(actual,literal["browser"])
        if c.get("css_p3_centers"):
            indices={tuple(p):i for i,p in enumerate(pts)}
            results=[]
            for swatch,expected in zip(c["css_p3_centers"],r["css_reference"]):
                v=actual[indices[tuple(swatch["xy"])]]
                results.append({**swatch,"converted":v,"css_srgb":expected,"error_max":max(abs(a-b) for a,b in zip(v,expected))})
            rec["css_swatches"]=results
        if alpha is not None and im.info["icc_profile"][16:20]==b"RGB ":
            wrong=ImageCms.profileToProfile(native,ImageCms.ImageCmsProfile(BytesIO(im.info["icc_profile"])),
                                            ImageCms.createProfile("sRGB"),renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,outputMode="RGB")
            rec["wrong_matte_before_icc_vs_browser"]=err(sample(wrong,pts),r["browser"])
        out["records"].append(rec)
        print(c["id"],"browser",round(rec["decoded_vs_browser"]["mean_channel_error"],3),"->",
              round(rec["converted_vs_browser"]["mean_channel_error"],3),"p95",rec["converted_vs_browser"]["p95_max_channel_error"],
              "IM",round(rec["converted_vs_imagemagick"]["mean_channel_error"],3),"p95",rec["converted_vs_imagemagick"]["p95_max_channel_error"],
              "max",rec["converted_vs_browser"]["max_channel_error"],flush=True)
p=Path(__file__).with_name("results.json.gz");p.write_bytes(gzip.compress(json.dumps(out,separators=(",",":")).encode(),mtime=0))
print("result sha",sha(p.read_bytes()))
