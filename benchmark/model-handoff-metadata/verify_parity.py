"""Check exact historical wire evidence, unchanged defaults, and wheel scope."""
from pathlib import Path
import base64,gzip,hashlib,importlib.util,json,statistics,sys,time,zipfile
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
base,target,basewheel,newwheel,fixtures,out=map(lambda v:Path(v).resolve(),sys.argv[1:])
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
def members(p):
 with zipfile.ZipFile(p) as z:return {n.split("/",1)[-1] if ".dist-info/" in n else n:z.read(n) for n in z.namelist()}
a,b=members(basewheel),members(newwheel)
assert a.keys()==b.keys()
changed=[n for n in a if a[n]!=b[n]]
assert set(changed)=={"blindsight/__init__.py","blindsight/mcp_server.py","METADATA","RECORD"},changed
# Actual public/non-sensitive authored example defaults, text and JSON exact.
ex=ROOT/"examples";img=ex/"images";views=ex/"viewport-overlap"
defaults=[img/"receipt.png",img/"qr_code.png",img/"bar_chart.png",img/"price_table.png",
          img/"blindsight_logo.png",ex/"indexed-color/simple.png",ex/"display-coordinates/order-encoded.jpg",
          ex/"animation-frames/status.gif",ROOT/"tests/fixtures/avif/colors-animated-8bpc.avif"]
for p in defaults:
 for fmt in ("text","json"):
  assert wire.call_cli(target,[p,"-f",fmt])==wire.call_cli(base,[p,"-f",fmt]),p.name
history=wire.old_archive_requests();probes=[("map_region",p) for p,_ in history];expected=[r for _,r in history]
ret=HERE.parent/"region-retention"
regs={r["id"]:r["existing_location"] for r in json.loads((ret/"registrations.json").read_text())}
for r in json.loads((ret/"verification.json").read_text())["cases"]:
 e=r["result"]
 if "reference_bbox" in e:box=e["reference_bbox"]
 else:
  p=next(p for p in json.loads((ret/"manifest.json").read_text())["pairs"] if p["id"]==r["pair"])
  s=next(q for q in p["regions"] if q["id"]==r["region"])["reference_box_pixels"]
  w,h=p["reference_size"];box=[v/d for v,d in zip(s,[w,h,w,h])]
 probes.append(("measure_region_retention",{"location":regs[r["pair"]],"region":box,"format":"json"}));expected.append(e)
for version,strict in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
 _,replies,_=wire.session(target,probes,version,strict)
 assert [wire.payload(x) for x in replies]==expected
history=[
 ("receipt","describe_image",{"source":str(img/"receipt.png"),"modules":["ocr","tables"],"ocr_order":"engine"}),
 ("qr","describe_image",{"source":str(img/"qr_code.png"),"modules":["codes"]}),
 ("diagram","describe_image",{"source":str(ex/"scoped-diagram/whole.png"),"modules":["diagram","containment","scoped_diagram"]}),
 ("animation","describe_image",{"source":str(ex/"animation-frames/status.gif"),"modules":["stats","colors"],"frame_index":2}),
 ("oriented","describe_image",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display"}),
 ("crop-display","inspect_region",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display","x0":.1,"y0":.1,"x1":.9,"y1":.75}),
 ("viewport-positive","measure_viewport_overlap",{"first":str(views/"first.png"),"second":str(views/"second.png")}),
 ("viewport-identical","measure_viewport_overlap",{"first":str(views/"first.png"),"second":str(views/"first.png")})]
archive=json.load(gzip.open(HERE.parent/"mcp-structured-evidence/frozen-results.json.gz","rt"))
_,replies,_=wire.session(target,[(t,a|{"format":"json"}) for _,t,a in history])
for (name,t,args),r in zip(history,replies):
 result=wire.payload(r)
 if "source" in args:result["source"]=result["source"].replace(args["source"],Path(args["source"]).name,1)
 assert result==archive[name]["data"],name
# A small observed session-wall cost check, not a performance ranking.
f=json.loads((HERE/"frozen.json").read_text())["paths"]
source=str(fixtures/f["jpeg-tagged"]["file"]);bad=(fixtures/f["invalid"]["file"]).read_bytes()
groups={"valid_stats":[("describe_image",{"source":source,"modules":["stats"],"format":"json"})]*10,
        "malformed_inline":[("describe_image",{"source":"data:image/png;base64,"+base64.b64encode(bad).decode(),"modules":["stats"],"format":"json"})]*10}
timing={}
for name,calls in groups.items():
 t=[]
 for label,p in [("base",base),("candidate",target)]:
  times=[]
  for _ in range(3):
   start=time.perf_counter();_,r,_=wire.session(p,calls);times.append(time.perf_counter()-start)
   assert all(x["isError"]==(name=="malformed_inline") for x in r)
  t.append({"phase":label,"seconds":times,"median_seconds":statistics.median(times)})
 timing[name]=t
out.write_text(json.dumps({"base_wheel_bytes":basewheel.stat().st_size,"candidate_wheel_bytes":newwheel.stat().st_size,"wheel_entries":len(a),"changed_entries":changed,
 "base_wheel_sha256":hashlib.sha256(basewheel.read_bytes()).hexdigest(),"candidate_wheel_sha256":hashlib.sha256(newwheel.read_bytes()).hexdigest(),
 "default_cli_text_json_exact":len(defaults)*2,"archived_geometry_replies_exact":len(probes)*4,"archived_descriptors_exact":len(history),
 "session_cost_includes_process_setup_and_10_calls":timing},indent=2)+"\n")
print("Installed defaults, archive geometry, descriptor and wheel scope exact.")
