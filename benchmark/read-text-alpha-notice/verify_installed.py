"""Verify ordinary public entrypoints and archived geometry/default outputs."""
import gzip,importlib.util,json,os,subprocess,sys,tempfile
from pathlib import Path
import jsonschema
import blindsight

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
base,target,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
ex=ROOT/"examples";im=ex/"images";view=ex/"viewport-overlap"
def run_cli(path,args):
    p=subprocess.run([str(path/"bin/blindsight"),*map(str,args)],env=wire.env(path),text=True,capture_output=True,timeout=60)
    return [p.returncode,p.stdout,p.stderr]
examples=[im/"qr_code.png",im/"receipt.png",im/"app_ui.png",ex/"display-coordinates/order-encoded.jpg"]
for p in examples:
    for suffix in ([],["-f","json"]):
        assert run_cli(base,[p,*suffix])==run_cli(target,[p,*suffix])
q=str(examples[0])
selected=[("describe_image",{"source":q,"modules":modules,"format":"json"}) for modules in (["stats"],["codes","stats","stats"],[],["unknown"])]
selected += [("describe_image",{"source":q,"modules":["stats"],"format":"json","max_chars":400}),
             ("inspect_region",{"source":q,"modules":["stats"],"format":"json","x0":.1,"y0":.1,"x1":.9,"y1":.9}),
             ("inspect_region",{"source":q,"modules":["stats"],"format":"json","x0":.1,"y0":.1,"x1":.1,"y1":.9}),
             ("measure_color_regions",{"source":q,"color":"#ff00ff","format":"json"})]
modes=(("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True))
for proto,strict in modes:
    _,a,_=wire.session(base,selected,proto,strict)
    tools,b,_=wire.session(target,selected,proto,strict)
    assert a==b
    if strict:
        schemas={t["name"]:t["outputSchema"] for t in tools if "outputSchema" in t}
        for (name,_),r in zip(selected,b):
            if not r["isError"]:
                jsonschema.validate(r["structuredContent"],schemas[name])
                assert r["structuredContent"]==wire.payload(r)
            else:assert "structuredContent" not in r
d=blindsight.extract(q,modules=["stats"])
full=d.to_text()
for n in (0,1,len(full)-1,len(full),len(full)+1):
    args=[q,"-m","stats","--max-chars",str(n)]
    assert run_cli(base,args)==run_cli(target,args)
    calls=[("describe_image",{"source":q,"modules":["stats"],"max_chars":n})]
    _,a,_=wire.session(base,calls);_,b,_=wire.session(target,calls);assert a==b
for modules in (["stats"],["codes","stats","stats"],[],["unknown"]):
    cmd=("import json,sys;from blindsight import extract;"
         "print(json.dumps(extract(sys.argv[1],modules=json.loads(sys.argv[2])).to_json(),sort_keys=True))")
    a=subprocess.run([str(base/"bin/python"),"-c",cmd,q,json.dumps(modules)],capture_output=True,text=True)
    b=subprocess.run([str(target/"bin/python"),"-c",cmd,q,json.dumps(modules)],capture_output=True,text=True)
    assert a.returncode==b.returncode and a.stdout==b.stdout
    if a.returncode:assert a.stderr.splitlines()[-1]==b.stderr.splitlines()[-1]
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
receipt={"installed_version":blindsight.__version__,"default_cli_exact":8,
         "selected_mcp_requests_exact":len(selected)*4,"strict_schema_validations":4,
         "budget_cli_exact":5,"budget_mcp_exact":5,"python_selection_exact":4,
         "historical_geometry_exact":len(probes)*4,"historical_descriptor_exact":len(history)}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt)
