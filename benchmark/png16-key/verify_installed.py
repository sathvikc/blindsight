"""Check the recipe via installed Python, CLI and actual MCP; replay old archives."""
import gzip,hashlib,importlib.util,json,subprocess,sys,tempfile
from pathlib import Path
import jsonschema
import numpy as np
from PIL import Image
import blindsight
from blindsight.mcp_server import _extract_from_source

HERE=Path(__file__).resolve().parent
target,raw,controls,out=map(lambda s:Path(s).resolve(),sys.argv[1:5])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
wire=load("wire",HERE.parent/"region-retention/verify.py")
recipe=load("recipe",HERE/"convert_trusted.py")
frozen=json.loads((HERE/"freeze.json").read_text())["cases"]
cases=[];negative=[];receipt=[]
with tempfile.TemporaryDirectory() as tmp:
 for r in frozen:
    if r["kind"]!="keyed":continue
    source=(controls if r["origin"]=="control" else raw)/r["file"]
    assert hashlib.sha256(source.read_bytes()).hexdigest()==r["sha256"]
    dest=Path(tmp)/("converted-"+r["file"])
    recipe.convert(source,dest)
    modules=["stats","colors"]
    a={"source":str(dest),"modules":modules,"format":"json"}
    box=(0,0,.5 if r["width"]>=8 else 1,.5 if r["height"]>=8 else 1);coords=dict(zip(("x0","y0","x1","y1"),box))
    py=blindsight.extract(str(dest),modules=modules).to_json()
    assert json.loads(wire.call_cli(target,[dest,"-m","stats,colors","-f","json"]))==py
    cases.append(("describe_image",a,py))
    if r["width"]>=4 and r["height"]>=4:
        crop=_extract_from_source(str(dest),modules=modules,crop=box).to_json()
        im=np.asarray(Image.open(dest))
        expected=im[:,:,:3].copy();expected[im[:,:,3]==0]=255
        b=[round(box[0]*r["width"]),round(box[1]*r["height"]),round(box[2]*r["width"]),round(box[3]*r["height"])]
        ref=Path(tmp)/"ref.png";Image.fromarray(expected[b[1]:b[3],b[0]:b[2]]).save(ref)
        assert crop["modules"]==blindsight.extract(str(ref),modules=modules).to_json()["modules"]
        cases.append(("inspect_region",a|coords,crop))
    else:
        # The preserved 3x4 unused-key fixture is below the existing 4x4 crop minimum.
        try:_extract_from_source(str(dest),modules=modules,crop=box)
        except Exception as e:assert "smaller than 4x4" in str(e)
        else:raise AssertionError("unexpected small crop acceptance")
    neg=a|{"source":str(source)}
    for fn in (lambda:blindsight.extract(str(source),modules=modules),lambda:_extract_from_source(str(source),modules=modules,crop=box)):
        try:fn()
        except ValueError as e:assert "16-bit PNG transparency keys are unsupported" in str(e)
        else:raise AssertionError("unexpected direct acceptance")
    cli=subprocess.run([str(target/"bin/blindsight"),str(source),"-m","stats,colors","-f","json"],env=wire.env(target),capture_output=True,text=True)
    assert cli.returncode and not cli.stdout and "16-bit PNG transparency keys are unsupported" in cli.stderr
    negative.extend([("describe_image",neg),("inspect_region",neg|coords)])
    receipt.append(r["file"])
 for strict in (False,True):
    tools,replies,_=wire.session(target,[(n,a) for n,a,_ in cases]+negative,strict=strict)
    schemas={t["name"]:t.get("outputSchema") for t in tools}
    for (name,_,expected),reply in zip(cases,replies):
        assert wire.payload(reply)==expected==reply["structuredContent"]
        if strict:jsonschema.validate(expected,schemas[name])
    for r in replies[len(cases):]:
        assert r["isError"] and "structuredContent" not in r and "16-bit PNG transparency keys are unsupported" in r["content"][0]["text"]

# Replay original geometry and descriptor archives, without touching their truth.
history=wire.old_archive_requests()
calls=[("map_region",p) for p,_ in history]
expected=[r for _,r in history]
ret=HERE.parent/"region-retention"
regs={r["id"]:r["existing_location"] for r in json.loads((ret/"registrations.json").read_text())}
for r in json.loads((ret/"verification.json").read_text())["cases"]:
    e=r["result"]
    if "reference_bbox" in e:box=e["reference_bbox"]
    else:
        p=next(p for p in json.loads((ret/"manifest.json").read_text())["pairs"] if p["id"]==r["pair"])
        source=next(q for q in p["regions"] if q["id"]==r["region"])["reference_box_pixels"]
        w,h=p["reference_size"]; box=[v/d for v,d in zip(source,[w,h,w,h])]
    calls.append(("measure_region_retention",{"location":regs[r["pair"]],"region":box,"format":"json"}));expected.append(e)
for version,strict in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
    _,replies,_=wire.session(target,calls,version,strict)
    assert [wire.payload(x) for x in replies]==expected
ex=HERE.parents[1]/"examples";img=ex/"images";view=ex/"viewport-overlap"
history=[
 ("receipt","describe_image",{"source":str(img/"receipt.png"),"modules":["ocr","tables"],"ocr_order":"engine"}),
 ("qr","describe_image",{"source":str(img/"qr_code.png"),"modules":["codes"]}),
 ("diagram","describe_image",{"source":str(ex/"scoped-diagram/whole.png"),"modules":["diagram","containment","scoped_diagram"]}),
 ("animation","describe_image",{"source":str(ex/"animation-frames/status.gif"),"modules":["stats","colors"],"frame_index":2}),
 ("oriented","describe_image",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display"}),
 ("crop-display","inspect_region",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display","x0":.1,"y0":.1,"x1":.9,"y1":.75}),
 ("viewport-positive","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
 ("viewport-identical","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"first.png")})]
archive=json.load(gzip.open(HERE.parent/"mcp-structured-evidence/frozen-results.json.gz","rt"))
_,replies,_=wire.session(target,[(t,a|{"format":"json"}) for _,t,a in history])
for (name,t,a),r in zip(history,replies):
    result=wire.payload(r)
    if "source" in a:result["source"]=result["source"].replace(a["source"],Path(a["source"]).name,1)
    assert result==archive[name]["data"],name
report={"version":blindsight.__version__,"installed_recipe_python_cli_exact":len(receipt),"independent_crop_modules_exact":len(cases)-len(receipt),"converted_crop_below_existing_minimum":1,
        "installed_original_python_overview_and_crop_refused":len(receipt)*2,"installed_original_cli_refused":len(receipt),
        "normal_and_strict_mcp_successes":len(cases)*2,"normal_and_strict_mcp_errors":len(negative)*2,
        "archived_geometry_exact":len(calls)*4,"archived_descriptors_exact":len(history),"cases":receipt}
out.write_text(json.dumps(report,indent=2)+"\n")
print(out.read_text())
