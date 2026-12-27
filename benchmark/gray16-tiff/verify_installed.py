"""Installed wheel CLI/MCP verification plus historical geometry/descriptor replay."""
import gzip,importlib.util,json,sys,subprocess,tempfile
from pathlib import Path
import jsonschema,numpy as np,tifffile
from PIL import Image
import blindsight
from blindsight.mcp_server import _extract_from_source
from freeze import orientation,proxy,array_hash,digest
HERE=Path(__file__).resolve().parent
base,target,original,fixtures,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
rows=json.loads((HERE/"frozen.json").read_text())["cases"]
modules=["stats","colors"];chosen=[r for r in rows if r["positive"]]
calls=[];expected=[];negative=[];text_calls=[];text_expected=[];crop_count=0;unrelated=0
with tempfile.TemporaryDirectory() as tmp:
    for row in chosen:
        f=str((original if row["root"]=="original" else fixtures)/row["file"]);p=Path(tmp)/"proxy.png"
        assert digest(Path(f).read_bytes())==row["sha256"]
        with tifffile.TiffFile(f) as t:a=t.pages[0].asarray()
        assert array_hash(a.astype("<u2"))==row["sample_sha256"]
        im=Image.fromarray(proxy(orientation(a,row["orientation"])))
        assert array_hash(np.asarray(im))==row["expected_native_sha256"]
        im.save(p);ref=blindsight.extract(str(p),modules=modules)
        d=blindsight.extract(f,modules=modules)
        assert ref.to_json()["modules"]==d.to_json()["modules"]
        flags=[f,"-m","stats,colors"]
        assert json.loads(wire.call_cli(target,flags+["-f","json"]))==d.to_json()
        a0={"source":f,"modules":modules,"format":"json"}
        calls.append(("describe_image",a0));expected.append(d.to_json())
        if row["name"] in ("lunar-dem-u16","orientation6","one"):
            assert wire.call_cli(target,flags).rstrip("\n")==d.to_text()
            text_calls.append(("describe_image",a0|{"format":"text"}));text_expected.append(d.to_text())
        negative.extend([("describe_image",a0|{"page_index":0}),("describe_image",a0|{"color_mode":"icc-srgb"})])
        if min(im.size)<4:continue
        box=(.125,.2,.875,.8);coords=dict(zip(("x0","y0","x1","y1"),box))
        w,h=im.size;b=tuple(round(x*z) for x,z in zip(box,(w,h,w,h)))
        im.crop(b).save(p)
        for frame in ("native","display"):
            if row["name"]=="bigtiff" and frame=="display":
                negative.append(("inspect_region",a0|coords|{"coordinate_frame":frame}));continue
            dd=_extract_from_source(f,modules=modules,crop=box,coordinate_frame=frame)
            assert dd.region["box_pixels"]==list(b)
            assert dd.to_json()["modules"]==blindsight.extract(str(p),modules=modules).to_json()["modules"]
            calls.append(("inspect_region",a0|coords|{"coordinate_frame":frame}));expected.append(dd.to_json());crop_count+=1
    for row in rows:
        if row["positive"] or row["name"] in ("alpha16","truncated"):continue
        f=str((original if row["root"]=="original" else fixtures)/row["file"])
        flags=[f,"-m","stats,colors","-f","json"]
        assert json.loads(wire.call_cli(base,flags))==json.loads(wire.call_cli(target,flags))
        unrelated+=1
    for version,strict in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
        tools,replies,_=wire.session(target,calls+negative,version,strict)
        schemas={t["name"]:t.get("outputSchema") for t in tools}
        for (name,_),e,r in zip(calls,expected,replies):
            assert wire.payload(r)==e
            if version=="2025-06-18":assert r["structuredContent"]==e
            else:assert "structuredContent" not in r
            if strict:jsonschema.validate(e,schemas[name])
        assert all(r["isError"] and "structuredContent" not in r for r in replies[len(calls):])
    _,r,_=wire.session(target,text_calls)
    assert [x["content"][0]["text"] for x in r]==text_expected
# Existing default examples and historical transport.
default_examples=[HERE.parents[1]/"examples"/"images"/n for n in ("receipt.png","qr_code.png")]
default_examples.append(HERE.parents[1]/"examples"/"display-coordinates"/"order-encoded.jpg")
for p in default_examples:
    assert json.loads(wire.call_cli(base,[p,"-f","json"]))==json.loads(wire.call_cli(target,[p,"-f","json"]))
    assert wire.call_cli(base,[p]).rstrip("\n")==wire.call_cli(target,[p]).rstrip("\n")
history=wire.old_archive_requests()
probes=[("map_region",p) for p,_ in history];old_expected=[r for _,r in history]
ret=HERE.parent/"region-retention"
regs={r["id"]:r["existing_location"] for r in json.loads((ret/"registrations.json").read_text())}
for r in json.loads((ret/"verification.json").read_text())["cases"]:
    e=r["result"]
    if "reference_bbox" in e:box=e["reference_bbox"]
    else:
        p=next(p for p in json.loads((ret/"manifest.json").read_text())["pairs"] if p["id"]==r["pair"])
        s=next(q for q in p["regions"] if q["id"]==r["region"])["reference_box_pixels"]
        w,h=p["reference_size"];box=[v/d for v,d in zip(s,[w,h,w,h])]
    probes.append(("measure_region_retention",{"location":regs[r["pair"]],"region":box,"format":"json"}));old_expected.append(e)
for version,strict in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
    _,replies,_=wire.session(target,probes,version,strict)
    assert [wire.payload(x) for x in replies]==old_expected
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
receipt={"installed_version":blindsight.__version__,"fixed_python_cli_overviews":len(chosen),"fixed_native_or_display_crops":crop_count,"unrelated_cli_exact":unrelated,"legacy_default_json_and_text_exact":len(default_examples),"four_mcp_modes_successes":len(calls)*4,"strict_schema_validations":len(calls),"four_mcp_modes_errors":len(negative)*4,"mcp_text_exact":len(text_calls),"archived_geometry_exact":len(probes)*4,"archived_descriptors_exact":len(history)}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt)
