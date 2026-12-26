"""Replay all frozen cases using the production color view, not the prototype."""
from pathlib import Path
import gzip,json,hashlib,sys
from PIL import Image
import numpy as np
from blindsight.context import load_context
from blindsight import extract,__version__
from blindsight.mcp_server import _extract_from_source

raw,controls,output=map(Path,sys.argv[1:4])
here=Path(__file__).with_name("freeze.json")
freeze=json.loads(here.read_text())
refs=json.loads(gzip.decompress(Path(__file__).with_name("references.json.gz").read_bytes()))
prototype=json.loads(gzip.decompress(Path(__file__).with_name("results.json.gz").read_bytes()))
by_ref={r["id"]:r for r in refs["records"]};by_proto={r["id"]:r for r in prototype["records"]}
sha=lambda b:hashlib.sha256(b).hexdigest()
def error(a,b):
 d=np.abs(np.asarray(a,dtype=np.int16)-np.asarray(b,dtype=np.int16))
 return {"mean":float(d.mean()),"p95":float(np.percentile(d.max(axis=1),95)),"max":int(d.max())}
rows=[]
for row in freeze["cases"]:
 f=(raw if row["directory"]=="source" else controls)/row["file"]
 assert sha(f.read_bytes())==row["sha256"]
 if row["kind"] not in {"rgb-matrix","gray","alpha","orientation"}:
  reasons=[]
  for operation in (lambda:extract(str(f),modules=["stats"],color_mode="icc-srgb"),
                    lambda:_extract_from_source(str(f),modules=["stats"],crop=(0,0,.5,.5),color_mode="icc-srgb")):
   try:operation()
   except (ValueError,OSError,SyntaxError,EOFError) as exc:reasons.append(str(exc))
   else:raise AssertionError(("unexpected accepted",row["id"]))
  rows.append({"id":row["id"],"status":"refused","overview_crop_reasons":reasons});continue
 r=by_ref[row["id"]];p=by_proto[row["id"]];pts=r["sample_coordinates"]
 ctx=load_context(str(f),composite_alpha=True,color_mode="icc-srgb")
 try:
  assert ctx.color_view is not None and ctx.visual_pil.info.get("icc_profile") is None
  vals=[list(ctx.visual_pil.getpixel((x,y))) for x,y in pts]
  measured=error(vals,p["converted_samples"])
  browser=error(vals,r["browser"]);magick=error(vals,r["imagemagick"])
  assert browser["mean"]<=2 and browser["p95"]<=5 and magick["mean"]<=1.5 and magick["p95"]<=3,(row["id"],browser,magick)
  if row["kind"]=="alpha":assert browser["max"]<=4
  if row["id"]=="wpt-swap":assert browser["max"]<=2
  if row.get("orientation")==6:
   display=load_context(str(f),composite_alpha=True,color_mode="icc-srgb",coordinate_frame="display")
   try:
    assert display.visual_pil.size==ctx.visual_pil.size[::-1]
    assert np.array_equal(np.asarray(display.visual_pil),np.rot90(np.asarray(ctx.visual_pil),-1))
    assert [list(display.visual_pil.getpixel((ctx.height-1-y,x))) for x,y in pts]==vals
   finally:display.pil.close()
  rows.append({"id":row["id"],"status":"converted","sample_count":len(vals),
               "prototype_difference":measured,"browser":browser,"imagemagick":magick,
               "source_icc_preserved":bool(ctx.pil.info["icc_profile"]),"color_view":ctx.color_view,
               "alpha_view":ctx.image_view})
 finally:ctx.pil.close()
output.write_text(json.dumps({"version":__version__,"rows":rows},indent=2)+"\n")
print(sum(r["status"]=="converted" for r in rows),"converted",sum(r["status"]=="refused" for r in rows),"refused overview and crop")
print("maximum prototype sample delta",max(r["prototype_difference"]["max"] for r in rows if r["status"]=="converted"))
