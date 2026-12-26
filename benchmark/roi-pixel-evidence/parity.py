"""Verify no installed package or historical evidence change for the study."""
from __future__ import annotations
from hashlib import sha256
import gzip
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
A,B,BASE_WHEEL,NEW_WHEEL,OUT,ASSETS=map(lambda p:Path(p).resolve(),sys.argv[1:7])
def wheel_members(path):
    with zipfile.ZipFile(path) as z:
        return {name:sha256(z.read(name)).hexdigest() for name in sorted(z.namelist())}
files=wheel_members(BASE_WHEEL)
assert files==wheel_members(NEW_WHEEL)
spec=importlib.util.spec_from_file_location("retention_verify",HERE.parent/"region-retention/verify.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
archive=old.old_archive_requests()
registrations=json.loads((HERE.parent/"region-retention/registrations.json").read_text())
manifest=json.loads((HERE.parent/"region-retention/manifest.json").read_text())
verified=json.loads((HERE.parent/"region-retention/verification.json").read_text())["cases"]
retention=[]
for pair,record in zip(manifest["pairs"],registrations):
    assert pair["id"]==record["id"]
    for roi in pair["regions"]:
        w,h=pair["reference_size"]
        box=[v/d for v,d in zip(roi["reference_box_pixels"],[w,h,w,h])]
        expected=next(v["result"] for v in verified if v["pair"]==pair["id"] and v["region"]==roi["id"])
        retention.append(({"location":record["existing_location"],"region":box,"format":"json"},expected))
assert len(retention)==24
all_geo=[("map_region",req,expected) for req,expected in archive]+[("measure_region_retention",req,expected) for req,expected in retention]
geo_count=0
for version,strict in [(v,False) for v in old.PROTOCOLS]+[(old.PROTOCOLS[-1],True)]:
    calls=[(name,req if not strict else {k:v for k,v in req.items() if k!="format"}) for name,req,_ in all_geo]
    ta,ra,_=old.session(A,calls,version,strict);tb,rb,_=old.session(B,calls,version,strict)
    assert ta==tb and ra==rb
    for (_,_,expected),reply in zip(all_geo,rb):assert old.payload(reply)==expected
    geo_count+=len(calls)
# Exact historical descriptor archive, real installed stdio; source names only are normalized.
ex=ROOT/"examples";img=ex/"images";view=ex/"viewport-overlap"
hs=[
  ("receipt","describe_image",{"source":str(img/"receipt.png"),"modules":["ocr","tables"],"ocr_order":"engine"}),
  ("qr","describe_image",{"source":str(img/"qr_code.png"),"modules":["codes"]}),
  ("diagram","describe_image",{"source":str(ex/"scoped-diagram/whole.png"),"modules":["diagram","containment","scoped_diagram"]}),
  ("animation","describe_image",{"source":str(ex/"animation-frames/status.gif"),"modules":["stats","colors"],"frame_index":2}),
  ("oriented","describe_image",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display"}),
  ("crop-display","inspect_region",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],
                                    "coordinate_frame":"display","x0":.1,"y0":.1,"x1":.9,"y1":.75}),
  ("viewport-positive","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
  ("viewport-identical","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"first.png")})]
historical=json.load(gzip.open(HERE.parent/"mcp-structured-evidence/frozen-results.json.gz","rt"))
calls=[(tool,params|{"format":"json"}) for _,tool,params in hs]
_,ra,_=old.session(A,calls);_,rb,_=old.session(B,calls)
assert ra==rb
for (name,_,params),reply in zip(hs,rb):
    current=old.payload(reply)
    if "source" in params:current["source"]=current["source"].replace(params["source"],Path(params["source"]).name,1)
    assert current==historical[name]["data"],name
# Every current tool, seven text/JSON/negotiated strict modes. Real frozen ROI
# images exercise comparison while historical stored inputs test pure mapping.
q,r=ASSETS/"q00-0.png",ASSETS/"r00.png"
old_calls=[
    ("describe_image",{"source":str(img/"receipt.png"),"modules":["stats","ocr"]}),
    ("read_text",{"source":str(img/"receipt.png")}),
    ("inspect_region",{"source":str(img/"receipt.png"),"x0":.1,"y0":.1,"x1":.9,"y1":.9,"modules":["stats"]}),
    ("locate_image",{"query":str(q),"reference":str(r)}),
    ("compare_images",{"query":str(ASSETS/"q00-1.png"),"reference":str(r)}),
    ("find_occurrences",{"query":str(q),"reference":str(r)}),
    ("measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
    ("measure_color_regions",{"source":str(img/"receipt.png"),"color":"#ffffff"}),
    ("map_region",{k:v for k,v in archive[0][0].items() if k!="format"}),
    ("measure_region_retention",{k:v for k,v in retention[0][0].items() if k!="format"}),
    ("capabilities",{})]
n=0
for version,strict in [(v,False) for v in old.PROTOCOLS]+[(old.PROTOCOLS[-1],True)]:
    for fmt in ("json",) if strict else ("text","json"):
        calls=[(name,params|{"format":fmt} if name not in ("capabilities","read_text") else params) for name,params in old_calls]
        ta,ra,_=old.session(A,calls,version,strict);tb,rb,_=old.session(B,calls,version,strict)
        assert ta==tb and ra==rb
        n+=len(calls)
# Fresh installed CLI and Python native retained-region output.
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/"loc.json";req,expected=retention[0];path.write_text(json.dumps(req["location"]))
    for target in (A,B):
        cli=json.loads(old.call_cli(target,[path,"--measure-retention",*req["region"],"-f","json"]))
        assert cli==expected
        code="import json,sys,blindsight; print(json.dumps(blindsight.measure_region_retention(json.load(open(sys.argv[1])),json.loads(sys.argv[2]))))"
        actual=json.loads(subprocess.check_output([sys.executable,"-c",code,str(path),json.dumps(req["region"])],env=old.env(target),cwd=tmp,text=True))
        assert actual==expected
report={"wheel_members_exact":len(files),"wheel_member_sha256":files,"archived_mapping_cases":35,"archived_retention_cases":24,
        "geometry_reply_objects_exact_over_four_modes":geo_count,"archived_image_payloads_exact":len(hs),
        "all_existing_tool_reply_pairs_exact_over_seven_modes":n,"fresh_installed_python_cli_example_exact":True}
OUT.write_text(json.dumps(report,indent=2)+"\n")
print({k:v for k,v in report.items() if k!="wheel_member_sha256"},flush=True)
