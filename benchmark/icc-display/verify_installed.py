"""Actual installed Python, CLI and MCP overview/crop/error parity."""
from __future__ import annotations
import hashlib,importlib.util,json,subprocess,sys,tempfile
from pathlib import Path
import jsonschema
from PIL import Image
import blindsight
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source

HERE=Path(__file__).resolve().parent
target,raw,controls,out=map(lambda s:Path(s).resolve(),sys.argv[1:5])
assert blindsight.__version__=="0.29.0"
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("past_verify",HERE.parent/"region-retention/verify.py")
past=importlib.util.module_from_spec(spec);spec.loader.exec_module(past)
freeze=json.loads((HERE/"freeze.json").read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def check(row):
 f=(raw if row["directory"]=="source" else controls)/row["file"]
 assert sha(f.read_bytes())==row["sha256"];return f
def digest(data):return sha(json.dumps(data,sort_keys=True,separators=(",",":")).encode())
cases=[];neg=[];receipts=[]
with tempfile.TemporaryDirectory() as folder:
 for row in freeze["cases"]:
  f=check(row);common={"source":str(f),"modules":["stats","colors"],"color_mode":"icc-srgb","format":"json"}
  if row["kind"] not in {"rgb-matrix","gray","alpha","orientation"}:
   command=subprocess.run([str(target/"bin/blindsight"),str(f),"--color-mode","icc-srgb","-m","stats","-f","json"],
                          env=past.env(target),text=True,capture_output=True)
   assert command.returncode!=0 and not command.stdout,(row["id"],command.stdout)
   for operation in (lambda:blindsight.extract(str(f),modules=["stats"],color_mode="icc-srgb"),
              lambda:_extract_from_source(str(f),modules=["stats"],crop=(0,0,.5,.5),color_mode="icc-srgb")):
    try:operation()
    except (ValueError,OSError,SyntaxError,EOFError):pass
    else:raise AssertionError(row["id"])
   neg.extend([("describe_image",common),("inspect_region",common|{"x0":0,"y0":0,"x1":.5,"y1":.5})])
   receipts.append({"id":row["id"],"status":"refused","cli_status":command.returncode})
   continue
  frames=("native","display") if row["kind"]=="orientation" else ("native",)
  for frame in frames:
   a=common|{"coordinate_frame":frame}
   py=blindsight.extract(str(f),modules=a["modules"],color_mode="icc-srgb",coordinate_frame=frame).to_json()
   cli=json.loads(past.call_cli(target,[f,"--color-mode","icc-srgb","--coordinate-frame",frame,"-m","stats,colors","-f","json"]))
   assert py==cli,(row["id"],frame)
   cases.append(("describe_image",a,py))
   c=(.25,.25,.75,.75)
   crop_args=a|dict(zip(("x0","y0","x1","y1"),c))
   crop=_extract_from_source(str(f),modules=a["modules"],color_mode="icc-srgb",coordinate_frame=frame,crop=c).to_json()
   # Independently compose the full transformed, white-matted pixel crop.
   ctx=load_context(str(f),composite_alpha=True,color_mode="icc-srgb",coordinate_frame=frame)
   try:
    w,h=ctx.visual_pil.size;box=[round(c[0]*w),round(c[1]*h),round(c[2]*w),round(c[3]*h)]
    peer=Path(folder)/"reference.png";ctx.visual_pil.crop(box).save(peer)
    assert crop["region"]["box_pixels"]==box and crop["color_view"]==py["color_view"]
    assert crop["modules"]==blindsight.extract(str(peer),modules=a["modules"]).to_json()["modules"]
   finally:ctx.pil.close()
   cases.append(("inspect_region",crop_args,crop))
   receipts.append({"id":row["id"],"frame":frame,"status":"converted","view":py["color_view"],
                    "overview_sha256":digest(py),"crop_sha256":digest(crop)})
# The additional rejection is not an image/profile case: pairwise semantics.
example=str((HERE.parents[1]/"examples/icc-color/swapped.png").resolve())
neg.append(("locate_image",{"query":example,"reference":example,"format":"json","color_mode":"icc-srgb"}))
calls=[(name,args) for name,args,_ in cases]+neg
for strict in (False,True):
 tools,replies,_=past.session(target,calls,"2025-06-18",strict)
 schemas={t["name"]:t.get("outputSchema") for t in tools}
 for (name,_,expected),reply in zip(cases,replies):
  assert past.payload(reply)==expected==reply["structuredContent"]
  if strict:jsonschema.validate(expected,schemas[name])
  else:assert schemas[name] is None
 assert all(r["isError"] and "structuredContent" not in r for r in replies[len(cases):])
# Text-only read_text also carries the explicit color assumption.
_,reply,_=past.session(target,[("read_text",{"source":example,"color_mode":"icc-srgb"})])
assert not reply[0]["isError"] and "converted to 8-bit sRGB" in reply[0]["content"][0]["text"]
out.write_text(json.dumps({"version":blindsight.__version__,"python_cli_equal_overviews":len(cases)//2,
                  "independently_composed_crop_modules_equal":len(cases)//2,"actual_mcp_successful_calls":2*len(cases),
                  "strict_mcp_schema_validated":len(cases),"mcp_error_calls":2*len(neg),"installed_negative_source_cases":len(neg)//2,
                  "read_text_notice":True,"receipts":receipts},indent=2)+"\n")
print("installed",len(cases)//2,"overview and crop cases",len(neg)//2,"negative sources",2*len(cases),"successful MCP",2*len(neg),"MCP refusals")
