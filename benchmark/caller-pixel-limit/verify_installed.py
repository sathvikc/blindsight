"""Compare installed wheel receipts and actual CLI/MCP entrypoint behavior."""
import gzip, importlib.util, json, os, subprocess, sys, tempfile
from pathlib import Path

from PIL import Image
import blindsight
import jsonschema

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
base, target, out = map(lambda x: Path(x).resolve(), sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec = importlib.util.spec_from_file_location("wire", HERE.parent / "region-retention" / "verify.py")
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
version = Image.__version__
view = ROOT / "examples/viewport-overlap"
im = ROOT / "examples/images"
a,b = view / "first.png",view / "second.png"
failed = "image exceeds 737279 pixels"

def run_cli(env, args, limit=None):
    if limit is None:
        cmd = [str(env / "bin/blindsight"), *map(str,args)]
    else:
        cmd = [str(env / "bin/python"), "-c",
               f"from PIL import Image; Image.MAX_IMAGE_PIXELS={limit}; from blindsight.cli import main; raise SystemExit(main())",
               *map(str,args)]
    return subprocess.run(cmd, env=wire.env(env), capture_output=True, text=True, timeout=30)

def limited_mcp(env, calls, protocol, strict):
    frames = [dict(jsonrpc="2.0", id=1,method="initialize",params=dict(protocolVersion=protocol,capabilities={},clientInfo={"name":"limit","version":"1"})),
              dict(jsonrpc="2.0",method="notifications/initialized"),
              dict(jsonrpc="2.0",id=2,method="tools/list")]
    frames.extend(dict(jsonrpc="2.0",id=i,method="tools/call",params=dict(name=n,arguments=a)) for i,(n,a) in enumerate(calls,3))
    cmd=[str(env/"bin/python"),"-c","from PIL import Image; Image.MAX_IMAGE_PIXELS=737279; from blindsight.mcp_server import main; main()"]
    p=subprocess.run(cmd,input="".join(json.dumps(x)+"\n" for x in frames),text=True,capture_output=True,env=wire.env(env,strict),check=True,timeout=30)
    results=[json.loads(line)["result"] for line in p.stdout.splitlines()]
    assert results[0]["protocolVersion"]==protocol and len(results)==len(calls)+2
    return results[1]["tools"],results[2:]

modes=(("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True))
with tempfile.TemporaryDirectory() as tmp:
    query=Path(tmp)/"query.png"
    with Image.open(a) as image:image.crop((20,60,180,220)).save(query)
    cli_cases=[[a,"--overlap-with",b],[query,"--find-occurrences-in",a]]
    for args in cli_cases:
        for suffix in ([],["-f","json"]):
            x,y=(run_cli(p,args+suffix) for p in (base,target))
            assert x.returncode==y.returncode==0 and x.stdout==y.stdout
            x,y=(run_cli(p,args+suffix,737279) for p in (base,target))
            assert x.returncode==0 and y.returncode!=0 and failed in y.stderr
    calls=[
        ("measure_viewport_overlap",{"first":str(a),"second":str(b),"format":"json"}),
        ("find_occurrences",{"query":str(query),"reference":str(a),"format":"json"}),
    ]
    for proto,strict in modes:
        _,old,_=wire.session(base,calls,proto,strict)
        tools,new,_=wire.session(target,calls,proto,strict)
        assert old==new
        if strict:
            schemas={x["name"]:x["outputSchema"] for x in tools if "outputSchema" in x}
            for (name,_),reply in zip(calls,new):
                jsonschema.validate(reply["structuredContent"],schemas[name])
                assert wire.payload(reply)==reply["structuredContent"]
        _,old=limited_mcp(base,calls,proto,strict)
        _,new=limited_mcp(target,calls,proto,strict)
        for x,y in zip(old,new):
            assert not x["isError"] and y["isError"] and "structuredContent" not in y and failed in y["content"][0]["text"]
    text_calls=[(n,args|{"format":"text"}) for n,args in calls]
    _,old,_=wire.session(base,text_calls);_,new,_=wire.session(target,text_calls)
    assert old==new
    _,old=limited_mcp(base,text_calls,"2025-06-18",False)
    _,new=limited_mcp(target,text_calls,"2025-06-18",False)
    for x,y in zip(old,new):
        assert not x["isError"] and y["isError"] and failed in y["content"][0]["text"]

# Unchanged ordinary CLI defaults, including non-pairwise work.
for example in (im/"qr_code.png",im/"receipt.png",im/"app_ui.png",ROOT/"examples/display-coordinates/order-encoded.jpg"):
    for suffix in ([],["-f","json"]):
        assert wire.call_cli(base,[example,*suffix])==wire.call_cli(target,[example,*suffix])

# Verify the same 236 archived geometry and eight descriptor payloads as 0.32.3.
ex = ROOT / "examples"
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
receipt={"pillow":version,"installed_version":blindsight.__version__,
         "default_pairwise_cli_json_text_exact":4,"limited_cli_refusals_fixed":4,
         "default_pairwise_mcp_exact":8,"limited_mcp_refusals_fixed":8,"strict_schemas":2,
         "pairwise_mcp_text_exact":2,"limited_mcp_text_refusals_fixed":2,
         "ordinary_default_cli_json_text_exact":8,"historical_geometry_exact":len(probes)*4,
         "historical_descriptor_exact":len(history)}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt)
