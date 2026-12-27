"""Actual installed Python/CLI parity, strict schemas and archived results."""
import gzip,importlib.util,json,os,subprocess,sys,tempfile
from pathlib import Path
import jsonschema
import blindsight
from exercise import prepare,call_list

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
base,target,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
ex=ROOT/"examples";im=ex/"images";view=ex/"viewport-overlap"
def run_cli(env,args):
    p=subprocess.run([str(env/"bin/blindsight"),*map(str,args)],env=wire.env(env),text=True,capture_output=True,timeout=60)
    return [p.returncode,p.stdout,p.stderr]
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp);prepare(folder)
    calls=call_list()
    options=["--locate-in","--compare-to","--find-occurrences-in","--overlap-with"]
    for (name,args),option in zip(calls,options):
        a,b=map(lambda value:folder/value,args.values())
        for fmt in ([],["-f","json"]):
            cmd=[a,option,b,*fmt]
            x,y=(run_cli(p,cmd) for p in (base,target));assert x==y and x[0]==0
            for extras in (["--frame-index","0"],["--frame-index","1"],["--page-index","0"],["--page-index","1"]):
                x,y=(run_cli(p,cmd+extras) for p in (base,target));assert x==y
                assert (x[0]==0) if extras==["--frame-index","0"] else (x[0]==2 and "does not accept extraction options" in x[2])
        cmd=f"import sys,json,blindsight;print(json.dumps(blindsight.{name}(*sys.argv[1:]),sort_keys=True))"
        x,y=(subprocess.check_output([str(p/"bin/python"),"-c",cmd,str(a),str(b)],text=True,env=wire.env(p)) for p in (base,target))
        assert x==y and json.loads(x)==json.loads(run_cli(target,[a,option,b,"-f","json"])[1])
    args=[(n,{k:str(folder/v) for k,v in a.items()}) for n,a in calls]
    old,new=wire.session(base,[(n,a|{"format":"json"}) for n,a in args],"2025-06-18",True),wire.session(target,[(n,a|{"format":"json"}) for n,a in args],"2025-06-18",True)
    assert old[0]==new[0] and old[1]==new[1]
    schemas={t["name"]:t["outputSchema"] for t in new[0] if "outputSchema" in t}
    for (n,_),r in zip(args,new[1]):
        jsonschema.validate(r["structuredContent"],schemas[n])
        assert wire.payload(r)==r["structuredContent"]
    # Existing unrelated explicit option refusals and early missing path behavior.
    rejects=[(n,a|{k:v,"format":"json"}) for n,a in args for k,v in (("coordinate_frame","display"),("ocr_order","engine"),("color_mode","icc-srgb"))]
    _,a,_=wire.session(base,rejects);_,b,_=wire.session(target,rejects);assert a==b and all(r["isError"] for r in b)
    bad=[(n,{k:"missing.png" for k in a}|{"frame_index":1,"format":"json"}) for n,a in args]
    _,a,_=wire.session(base,bad);_,b,_=wire.session(target,bad)
    assert all("existing local image" in r["content"][0]["text"] for r in a)
    assert all(r["isError"] and "later frame selection" in r["content"][0]["text"] for r in b)
for p in (im/"qr_code.png",im/"receipt.png",im/"app_ui.png",ex/"display-coordinates/order-encoded.jpg"):
    for fmt in ([],["-f","json"]):assert run_cli(base,[p,*fmt])==run_cli(target,[p,*fmt])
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
for ver,strict in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
    _,replies,_=wire.session(target,probes,ver,strict);assert [wire.payload(x) for x in replies]==expected
history=[
 ("receipt","describe_image",{"source":str(im/"receipt.png"),"modules":["ocr","tables"],"ocr_order":"engine"}),
 ("qr","describe_image",{"source":str(im/"qr_code.png"),"modules":["codes"]}),
 ("diagram","describe_image",{"source":str(ex/"scoped-diagram/whole.png"),"modules":["diagram","containment","scoped_diagram"]}),
 ("animation","describe_image",{"source":str(ex/"animation-frames/status.gif"),"modules":["stats","colors"],"frame_index":2}),
 ("oriented","describe_image",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display"}),
 ("crop-display","inspect_region",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display","x0":.1,"y0":.1,"x1":.9,"y1":.75}),
 ("viewport-positive","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
 ("viewport-identical","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"first.png")})]
archive=json.load(gzip.open(HERE.parent/"mcp-structured-evidence/frozen-results.json.gz","rt"))
_,replies,_=wire.session(target,[(t,a|{"format":"json"}) for _,t,a in history])
for (name,t,a),reply in zip(history,replies):
    result=wire.payload(reply)
    if "source" in a:result["source"]=result["source"].replace(a["source"],Path(a["source"]).name,1)
    assert result==archive[name]["data"],name
receipt={"installed_version":blindsight.__version__,"pairwise_cli_default_json_text_exact":8,
         "pairwise_cli_zero_exact":8,"pairwise_cli_unsupported_exact":24,"python_pairwise_exact":4,
         "strict_schema_validations":4,"other_existing_refusals_exact":12,"missing_path_early_selector_refusals":4,
         "default_cli_exact":8,"historical_geometry_exact":len(probes)*4,"historical_descriptor_exact":len(history)}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt)
