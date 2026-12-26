"""Installed Python/CLI/MCP parity plus unchanged default descriptors and archives."""
from __future__ import annotations

import gzip,hashlib,importlib.util,json,sys,tempfile
from pathlib import Path
import jsonschema
from PIL import Image,ImageOps
import blindsight
from blindsight.mcp_server import _extract_from_source

HERE=Path(__file__).resolve().parent
base,target,fixture,raw,out=map(lambda p:Path(p).resolve(),sys.argv[1:6])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention/verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
manifest=json.loads((HERE/'manifest.json').read_text())
results={r['id']:r for r in json.loads((HERE/'results.json').read_text())['rows']}
sha=lambda b:hashlib.sha256(b).hexdigest()
calls=[];text_calls=[];cli_checks=0;crop_checks=0;special_checks=0
def check(file,opts=None,flags=None,expected=None):
    global cli_checks
    opts=opts or {};flags=flags or []
    d=blindsight.extract(str(file),modules=["indexed_color"],**opts)
    j=d.to_json();t=d.to_text()
    assert d.get("indexed_color").available
    if expected is not None:
        assert sha("\n".join(d.get("indexed_color").render(d.get("indexed_color").data)).encode("ascii"))==expected
    argv=[file,"-m","indexed_color",*flags]
    assert json.loads(wire.call_cli(target,argv+["-f","json"]))==j
    assert wire.call_cli(target,argv).rstrip("\n")==t
    cli_checks+=1
    args={"source":str(file),"modules":["indexed_color"]}|opts
    calls.append(("describe_image",args|{"format":"json"},j))
    text_calls.append(("describe_image",args|{"format":"text"},t))
    return d
with tempfile.TemporaryDirectory() as temp:
    temp=Path(temp)
    for entry in manifest['cases']:
        s=entry['source'];k=s['id'];file=fixture/(k+'.png')
        assert sha(file.read_bytes())==entry['canonical']['png_sha256']
        d=check(file,expected=entry['palette_payload']['body_sha256'])
        box=(.1,.1,.9,.9)
        c=_extract_from_source(str(file),modules=["indexed_color"],crop=box)
        cropped=temp/(k+"-crop.png")
        with Image.open(file) as im:im.crop(tuple(c.region["box_pixels"])).save(cropped)
        assert c.get("indexed_color").data==blindsight.extract(str(cropped),modules=["indexed_color"]).get("indexed_color").data
        args={"source":str(file),"modules":["indexed_color"]}|dict(zip(("x0","y0","x1","y1"),box))
        calls.append(("inspect_region",args|{"format":"json"},c.to_json()))
        text_calls.append(("inspect_region",args|{"format":"text"},c.to_text()));crop_checks+=1
    for k in ("q01","q05","q16"):
        s=next(x['source'] for x in manifest['cases'] if x['source']['id']==k)
        file=raw/s['file'];assert sha(file.read_bytes())==s['source_sha256']
        check(file,{"coordinate_frame":"display"},["--coordinate-frame","display"],results[k]['original_body_sha256'])
    ex=HERE.parents[1]/"examples"
    check(ex/"display-coordinates/order-encoded.jpg",{"coordinate_frame":"display"},["--coordinate-frame","display"]);special_checks+=1
    check(ex/"animation-frames/status.gif",{"frame_index":2},["--frame-index",2]);special_checks+=1
    alpha=temp/"alpha.png"
    a=Image.new("RGBA",(64,32),(200,50,10,0));a.paste((10,80,100,128),(20,0,64,32));a.save(alpha)
    check(alpha);special_checks+=1
    apng=temp/"apng.png"
    a=Image.new("RGBA",(48,40),(255,0,0,255));b=Image.new("RGBA",(48,40),(0,0,255,128))
    a.save(apng,save_all=True,append_images=[b],duration=100,blend=0,disposal=0)
    check(apng,{"frame_index":1},["--frame-index",1]);special_checks+=1
    from PIL import ImageCms
    profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    tag=temp/"icc.png";Image.new("RGB",(32,24),(153,0,0)).save(tag,icc_profile=profile)
    check(tag,{"color_mode":"icc-srgb"},["--color-mode","icc-srgb"]);special_checks+=1
    # Real whole-section text response at a smaller presentation budget.
    sample=fixture/"q13.png"
    d=blindsight.extract(str(sample),modules=["indexed_color"])
    limit=len(d.to_text())-1;expected=d.to_text(max_chars=limit)
    assert "omitted complete sections (budget): indexed_color (available)" in expected and "Indexed RGB" not in expected
    assert wire.call_cli(target,[sample,"-m","indexed_color","--max-chars",limit]).rstrip("\n")==expected
    text_calls.append(("describe_image",{"source":str(sample),"modules":["indexed_color"],"format":"text","max_chars":limit},expected))
    # Normal JSON and text, plus strict native schema validations.
    for strict in (False,True):
        tools,replies,_=wire.session(target,[(n,a) for n,a,_ in calls],strict=strict)
        schemas={t["name"]:t.get("outputSchema") for t in tools}
        for (name,_,res),reply in zip(calls,replies):
            assert wire.payload(reply)==res==reply["structuredContent"]
            if strict:jsonschema.validate(res,schemas[name])
    _,replies,_=wire.session(target,[(n,a) for n,a,_ in text_calls])
    for (_,_,expect),reply in zip(text_calls,replies):
        assert not reply["isError"] and reply["content"][0]["text"]==expect
    _,replies,_=wire.session(target,[("describe_image",{"source":str(sample),"modules":["indexed_color"],"format":"text"})],strict=True)
    assert replies[0]["isError"]
    # Exact unchanged default descriptors between base and candidate wheels.
    img=ex/"images";paths=[p for p in (img/"receipt.png",img/"qr_code.png",img/"app_ui.png",img/"bar_chart.png",ex/"display-coordinates/order-encoded.jpg",ex/"animation-frames/status.gif",fixture/"q01.png",fixture/"q05.png",fixture/"q13.png",fixture/"q18.png")]
    defaults=[]
    for f in paths:
        py=blindsight.extract(str(f));j=py.to_json();t=py.to_text()
        assert "indexed_color" not in j["modules"]
        for install in (base,target):
            assert json.loads(wire.call_cli(install,[f,"-f","json"]))==j
            assert wire.call_cli(install,[f]).rstrip("\n")==t
        defaults.append(("describe_image",{"source":str(f),"format":"json"},j))
    for install in (base,target):
        _,replies,_=wire.session(install,[(n,a) for n,a,_ in defaults])
        assert all(wire.payload(r)==exp for (_,_,exp),r in zip(defaults,replies))
# Historical geometry/descriptor archives rechecked on actual candidate.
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
report={"version":blindsight.__version__,"python_cli_json_text_exact":cli_checks,
        "canonical_exact_judged_payload":len(manifest["cases"]),"crop_static_module_exact":crop_checks,
        "explicit_view_cases":special_checks,"normal_and_strict_mcp_json_exact":len(calls)*2,
        "strict_schema_validations":len(calls),"normal_mcp_text_exact":len(text_calls),
        "strict_text_refused":1,"default_python_base_candidate_cli_text_json_mcp_exact":len(defaults),
        "archived_geometry_exact":len(probes)*4,"archived_descriptors_exact":len(history)}
out.write_text(json.dumps(report,indent=2)+"\n")
print(out.read_text())
