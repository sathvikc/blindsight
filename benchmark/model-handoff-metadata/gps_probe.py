"""Supplementary check of the decoded decimal forms of frozen GPS samples.

Original frozen marker list retains literal rational strings. This check adds
the actual distinctive decimal representations and exact EXIF object schema;
it does not establish absence under every possible numeric encoding or image.
"""
import importlib.util,json,sys
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent
base,candidate,fixtures,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py");wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
F=json.loads((HERE/'frozen.json').read_text())
paths=[fixtures/F["paths"][k]["file"] for k in ("jpeg-tagged","png-tagged")]
results=[]
for name,venv in (("base",base),("candidate",candidate)):
 for p in paths:
  with Image.open(p) as im:
   gps=im.getexif().get_ifd(34853)
   decimals=[str(gps[2][-1]),str(gps[4][-1])]
   assert decimals==["15.555","24.444"]
  for mods in (None,["exif"],["stats","colors"]):
   for fmt in ("text","json"):
    args=[p]+([] if mods is None else ["-m",",".join(mods)])+["-f",fmt]
    t=wire.call_cli(venv,args)
    assert all(x not in t for x in decimals)
    if fmt=="json":
     d=json.loads(t)
     if mods is None or mods==["exif"]:
      e=d["modules"]["exif"]["data"]
      assert e=={"present":True,"date":"2041-02-03","device":"MAKE_CANARY_73419 MODEL_CANARY_20279","gps":"available","orientation":"portrait"}
     else:assert "exif" not in d["modules"]
    results.append([name,p.suffix,"cli",mods,fmt,True])
   request={"source":str(p),"format":"json"}
   if mods is not None:request["modules"]=mods
   calls=[("describe_image",request),("inspect_region",request|{"x0":.1,"y0":.1,"x1":.9,"y1":.9})]
   _,r,_=wire.session(venv,calls,"2025-06-18",True)
   assert all(not x["isError"] and all(v not in json.dumps(x) for v in decimals) for x in r)
   for x in r:assert x["structuredContent"]==wire.payload(x)
   results.extend([[name,p.suffix,"mcp-strict-"+tool,mods,"json",True] for tool,_ in calls])
out.write_text(json.dumps({"actual_decoded_distinctive_components":["15.555","24.444"],"checks":results},indent=2)+"\n")
print(len(results),"supplementary decimal-form and exact EXIF checks")
