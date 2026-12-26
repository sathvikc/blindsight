"""Verify historical fixed geometry/descriptor archives and unchanged default wire output."""
from __future__ import annotations
import copy,gzip,importlib.util,json,sys,tempfile
from pathlib import Path
from PIL import Image

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
A,B,raw,controls,out=map(lambda p:Path(p).resolve(),sys.argv[1:6])
spec=importlib.util.spec_from_file_location("past_verify",HERE.parent/"region-retention/verify.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
history=old.old_archive_requests()
calls=[("map_region",p) for p,_ in history];expected=[r for _,r in history]
ret=HERE.parent/"region-retention"
regs={r["id"]:r["existing_location"] for r in json.loads((ret/"registrations.json").read_text())}
for r in json.loads((ret/"verification.json").read_text())["cases"]:
 e=r["result"]
 # Some indeterminate failures do not retain the rectangle in result.
 if "reference_bbox" in e:box=e["reference_bbox"]
 else:
  p=next(p for p in json.loads((ret/"manifest.json").read_text())["pairs"] if p["id"]==r["pair"])
  source=next(q for q in p["regions"] if q["id"]==r["region"])["reference_box_pixels"]
  w,h=p["reference_size"];box=[v/d for v,d in zip(source,[w,h,w,h])]
 calls.append(("measure_region_retention",{"location":regs[r["pair"]],"region":box,"format":"json"}));expected.append(e)
assert len(calls)==59
def normalized_discovery(before,after):
 b=copy.deepcopy(before);a=copy.deepcopy(after)
 for t in a:
  if t["name"] in {"describe_image","read_text","inspect_region"}:
   t["inputSchema"]["properties"].pop("color_mode")
   if t.get("outputSchema"):
    t["outputSchema"]["properties"].pop("color_view")
 assert a==b
protocols=[("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)]
for version,strict in protocols:
 ta,ra,_=old.session(A,calls,version,strict);tb,rb,_=old.session(B,calls,version,strict)
 normalized_discovery(ta,tb);assert ra==rb
 assert [old.payload(x) for x in rb]==expected
# Original archived descriptors from shipped examples.
ex=ROOT/"examples";img=ex/"images";view=ex/"viewport-overlap"
historical=[
 ("receipt","describe_image",{"source":str(img/"receipt.png"),"modules":["ocr","tables"],"ocr_order":"engine"}),
 ("qr","describe_image",{"source":str(img/"qr_code.png"),"modules":["codes"]}),
 ("diagram","describe_image",{"source":str(ex/"scoped-diagram/whole.png"),"modules":["diagram","containment","scoped_diagram"]}),
 ("animation","describe_image",{"source":str(ex/"animation-frames/status.gif"),"modules":["stats","colors"],"frame_index":2}),
 ("oriented","describe_image",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display"}),
 ("crop-display","inspect_region",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display","x0":.1,"y0":.1,"x1":.9,"y1":.75}),
 ("viewport-positive","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
 ("viewport-identical","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"first.png")})]
archived=json.load(gzip.open(ROOT/"benchmark/mcp-structured-evidence/frozen-results.json.gz","rt"))
hs=[(t,a|{"format":"json"}) for _,t,a in historical]
_,ra,_=old.session(A,hs);_,rb,_=old.session(B,hs);assert ra==rb
for (name,t,a),r in zip(historical,rb):
 result=old.payload(r)
 if "source" in a:result["source"]=result["source"].replace(a["source"],Path(a["source"]).name,1)
 assert result==archived[name]["data"],name
# Every previously supported tool's outputs across legacy/modern/strict,
# plus default and later APNG on the shipped example and tagged actual images.
with tempfile.TemporaryDirectory() as tmp:
 q=Path(tmp)/"patch.png"
 with Image.open(img/"app_ui.png") as im:im.convert("RGB").crop((30,40,180,185)).save(q)
 probe=[("describe_image",{"source":str(img/"receipt.png"),"modules":["stats","ocr"]}),
       ("read_text",{"source":str(img/"receipt.png")}),
       ("inspect_region",{"source":str(img/"receipt.png"),"x0":.1,"y0":.1,"x1":.9,"y1":.9,"modules":["stats"]}),
       ("locate_image",{"query":str(q),"reference":str(img/"app_ui.png")}),
       ("compare_images",{"query":str(q),"reference":str(img/"app_ui.png")}),
       ("find_occurrences",{"query":str(q),"reference":str(img/"app_ui.png")}),
       ("measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
       ("measure_color_regions",{"source":str(img/"receipt.png"),"color":"#ffffff"}),
       ("map_region",history[0][0]),("measure_region_retention",calls[35][1]),("capabilities",{}),
       ("describe_image",{"source":str(ex/"animation-frames/poster-apng.png"),"modules":["stats","colors"]}),
       ("describe_image",{"source":str(ex/"animation-frames/poster-apng.png"),"modules":["stats","colors"],"frame_index":2})]
 wire=0
 for version,strict in protocols:
  for fmt in ("json",) if strict else ("text","json"):
   cc=[(n,{**a,"format":fmt} if n not in ("read_text","capabilities") else a) for n,a in probe]
   ta,ra,_=old.session(A,cc,version,strict);tb,rb,_=old.session(B,cc,version,strict)
   normalized_discovery(ta,tb)
   for (name,_),r,s in zip(cc,ra,rb):
    if name=="capabilities":r["content"][0]["text"]=r["content"][0]["text"].replace("blindsight 0.28.0","blindsight 0.29.0",1)
    assert r==s,(name,version,strict,fmt)
    wire+=1
 # Actual real tagged files retain existing decoded descriptors.
 freeze=json.loads((HERE/"freeze.json").read_text())
 default_calls=[]
 for c in freeze["cases"]:
  if c["directory"]!="source":continue
  f=raw/c["file"]
  default_calls.append(("describe_image",{"source":str(f),"modules":["stats","colors"],"format":"json"}))
 _,ra,_=old.session(A,default_calls);_,rb,_=old.session(B,default_calls)
 assert ra==rb
out.write_text(json.dumps({"archived_geometry_exact_objects":59*4,"archived_descriptor_exact":len(historical),
 "old_wire_pairs_exact_except_version":wire,"tagged_or_untagged_actual_source_default_exact":len(default_calls),
 "discovery_delta":"only new color_mode property in three extraction tools and color_view in descriptor output schemas"},indent=2)+"\n")
print(out.read_text())
