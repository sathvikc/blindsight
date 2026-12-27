"""Verify installed fixed PNG16 transport, negative refusals, and archives."""
import gzip,importlib.util,json,sys,hashlib,zipfile,tempfile,subprocess
from pathlib import Path
import jsonschema,numpy as np,cv2
from PIL import Image
import blindsight
from blindsight.mcp_server import _extract_from_source
HERE=Path(__file__).resolve().parent
base,target,fixtures,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
rows=json.loads((HERE/"frozen.json").read_text())
modules=["stats","colors"];chosen=[r for r in rows if r["kind"]=="positive"]
calls=[];expected=[];negative=[];text_calls=[];text_expected=[];unrelated=0;crop_count=0
with tempfile.TemporaryDirectory() as tmp:
    for row in chosen:
        f=str(fixtures/row["file"]);p=Path(tmp)/"proxy.png"
        a=cv2.imread(f,cv2.IMREAD_UNCHANGED)
        assert hashlib.sha256(a.astype(">u2").tobytes()).hexdigest()==row["raw_samples_sha256"]
        target_gray=((a.astype(np.uint32)+128)//257).astype("uint8")
        im=Image.fromarray(target_gray).convert("RGB")
        assert hashlib.sha256(target_gray.tobytes()).hexdigest()==row["gray8_sha256"]
        im.save(p);ref=blindsight.extract(str(p),modules=modules)
        d=blindsight.extract(f,modules=modules)
        assert ref.to_json()["modules"]==d.to_json()["modules"]
        flags=[f,"-m","stats,colors"]
        assert json.loads(wire.call_cli(target,flags+["-f","json"]))==d.to_json()
        a0={"source":f,"modules":modules,"format":"json"}
        calls.append(("describe_image",a0));expected.append(d.to_json())
        if row["file"] in ("dirt.png","ramp.png","one-pixel.png"):
            assert wire.call_cli(target,flags).rstrip("\n")==d.to_text()
            text_calls.append(("describe_image",a0|{"format":"text"}));text_expected.append(d.to_text())
        if min(im.size)<4:continue
        box=(.125,.2,.875,.8);coords=dict(zip(("x0","y0","x1","y1"),box))
        for frame in (("native","display") if row["file"]=="oriented.png" else ("native",)):
            proxy=im.transpose(Image.Transpose.ROTATE_270) if frame=="display" else im
            w,h=proxy.size;b=tuple(round(x*z) for x,z in zip(box,(w,h,w,h)))
            proxy.crop(b).save(p)
            dd=_extract_from_source(f,modules=modules,crop=box,coordinate_frame=frame)
            assert dd.region["box_pixels"]==list(b)
            assert dd.to_json()["modules"]==blindsight.extract(str(p),modules=modules).to_json()["modules"]
            calls.append(("inspect_region",a0|coords|{"coordinate_frame":frame}));expected.append(dd.to_json());crop_count+=1
        if row["file"]=="oriented.png":
            flags2=flags+["--coordinate-frame","display"]
            dd=blindsight.extract(f,modules=modules,coordinate_frame="display")
            assert json.loads(wire.call_cli(target,flags2+["-f","json"]))==dd.to_json()
            calls.append(("describe_image",a0|{"coordinate_frame":"display"}));expected.append(dd.to_json())
    for row in rows:
        f=str(fixtures/row["file"]);flags=[f,"-m","stats,colors","-f","json"]
        if row["kind"]=="unchanged":
            assert json.loads(wire.call_cli(base,flags))==json.loads(wire.call_cli(target,flags))
            unrelated+=1
        if row["kind"]!="refuse":continue
        for env in (base,target):
            reply=subprocess.run([str(env/"bin/blindsight"),*flags],env=wire.env(env),capture_output=True,text=True)
            assert reply.returncode and not reply.stdout
        for opts in ({"source":f,"modules":modules,"format":"json"},):
            negative.append(("describe_image",opts));negative.append(("inspect_region",opts|{"x0":0,"x1":1,"y0":0,"y1":1}))
    for strict in (False,True):
        tools,replies,_=wire.session(target,calls+negative,strict=strict)
        schemas={t["name"]:t.get("outputSchema") for t in tools}
        for (name,_),e,r in zip(calls,expected,replies):
            assert wire.payload(r)==e==r["structuredContent"]
            if strict:jsonschema.validate(e,schemas[name])
        assert all(r["isError"] and "structuredContent" not in r for r in replies[len(calls):])
    _,r,_=wire.session(target,text_calls)
    assert [x["content"][0]["text"] for x in r]==text_expected
# Real historical default examples on both installed revisions.
default_examples=[HERE.parents[1]/"examples"/"images"/n for n in ("receipt.png","qr_code.png")]
default_examples.append(HERE.parents[1]/"examples"/"display-coordinates"/"order-encoded.jpg")
for p in default_examples:
    assert json.loads(wire.call_cli(base,[p,"-f","json"]))==json.loads(wire.call_cli(target,[p,"-f","json"]))
    assert wire.call_cli(base,[p]).rstrip("\n")==wire.call_cli(target,[p]).rstrip("\n")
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
receipt={"installed_version":blindsight.__version__,"fixed_python_cli_overviews":len(chosen),"fixed_native_or_display_crops":crop_count,"display_overview_cli":1,"unrelated_cli_exact":unrelated,"legacy_default_json_and_text_exact":len(default_examples),"normal_strict_mcp_successes":len(calls)*2,"strict_schema_validations":len(calls),"normal_strict_mcp_errors":len(negative)*2,"mcp_text_exact":len(text_calls),"archived_geometry_exact":len(probes)*4,"archived_descriptors_exact":len(history)}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt)
