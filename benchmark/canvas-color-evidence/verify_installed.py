"""Verify existing caller-known crop workflow and archived outputs on a fresh wheel."""
import gzip,hashlib,importlib.util,json,sys,tempfile
from pathlib import Path
import jsonschema
import numpy as np
from PIL import Image
import blindsight
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source

HERE=Path(__file__).resolve().parent
target,fixture,out=map(lambda p:Path(p).resolve(),sys.argv[1:4])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention/verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
frozen=json.loads((HERE/"freeze.json").read_text())["cases"]
sha=lambda b:hashlib.sha256(b).hexdigest()
calls=[];crop_count=0;alpha_count=0;overview_count=0
with tempfile.TemporaryDirectory() as tmp:
 for r in frozen:
    f=fixture/r["file"]
    assert sha(f.read_bytes())==r["input_sha256"]
    modules=["stats","colors","regions"]
    a={"source":str(f),"modules":modules,"format":"json"}
    py=blindsight.extract(str(f),modules=modules).to_json()
    assert json.loads(wire.call_cli(target,[f,"-m",",".join(modules),"-f","json"]))==py
    calls.append(("describe_image",a,py));overview_count+=1
    if r["kind"] not in ("actual-solid-composite","actual-alpha-control"):continue
    layer=fixture/r["layer_file"]
    assert sha(layer.read_bytes())==r["layer_sha256"]
    with Image.open(layer) as im:
        box=im.getchannel("A").getbbox()
    assert box
    w,h=r["width"],r["height"]
    l,t,R,B=box
    assert R-l>=4 and B-t>=4
    bounds=(l/w,t/h,R/w,B/h)
    if r["transparent_input"]:
        # Actual transparent source, no inferred mask or external source-layer file needed.
        with Image.open(f) as image:
            assert image.mode=="RGBA" and image.getchannel("A").getbbox()==box
        alpha_count+=1
    crop=_extract_from_source(str(f),modules=modules,crop=bounds).to_json()
    assert crop["region"]["box_pixels"]==list(box)
    ctx=load_context(str(f),composite_alpha=True)
    try:
        ref=Path(tmp)/"reference.png";ctx.visual_pil.convert("RGB").crop(box).save(ref)
        assert crop["modules"]==blindsight.extract(str(ref),modules=modules).to_json()["modules"]
    finally:ctx.pil.close()
    c=dict(zip(("x0","y0","x1","y1"),bounds))
    calls.append(("inspect_region",a|c,crop));crop_count+=1
 for strict in (False,True):
    tools,replies,_=wire.session(target,[(n,a) for n,a,_ in calls],strict=strict)
    schemas={t["name"]:t.get("outputSchema") for t in tools}
    for (name,_,res),reply in zip(calls,replies):
        assert wire.payload(reply)==res==reply["structuredContent"]
        if strict:jsonschema.validate(res,schemas[name])
# Retain the same independent archive checks as the previous core studies.
history=wire.old_archive_requests()
probes=[("map_region",p) for p,_ in history];expected=[r for _,r in history]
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
report={"version":blindsight.__version__,"python_cli_overview_exact":overview_count,
        "known_envelope_crop_modules_exact":crop_count,"actual_transparent_source_alpha_bounds_exact":alpha_count,
        "normal_and_strict_mcp_exact":len(calls)*2,"strict_schema_validations":len(calls),
        "archived_geometry_exact":len(probes)*4,"archived_descriptors_exact":len(history)}
out.write_text(json.dumps(report,indent=2)+"\n")
print(out.read_text())
