"""Verify installed unchanged OCR and historical wire parity."""
import gzip,importlib.util,json,sys,hashlib,zipfile
from pathlib import Path
import jsonschema,blindsight
HERE=Path(__file__).resolve().parent
base,target,fixtures,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
wheels=[next((base.parent/d).glob("*.whl")) for d in ("base-wheel","new-wheel")]
with zipfile.ZipFile(wheels[0]) as a,zipfile.ZipFile(wheels[1]) as b:
    assert set(a.namelist())==set(b.namelist())
    for n in a.namelist():assert a.read(n)==b.read(n),n
    entries=len(a.namelist())
rows=json.loads((HERE/"frozen.json").read_text())
chosen=[r for r in rows if r["id"] in ("dl-1200","dl-3100","dl-4000","bhl-150","enp-5","blank")]
calls=[];expected=[];text_calls=[];text_expected=[]
for row in chosen:
    f=str(fixtures/row["file"])
    for order in ("spatial","engine"):
        opts=dict(modules=["ocr"],ocr_order=order,ocr_word_extents=True,ocr_word_limit=2000)
        d=blindsight.extract(f,**opts)
        flags=[f,"-m","ocr","--ocr-order",order,"--ocr-word-extents","--ocr-word-limit","2000"]
        assert json.loads(wire.call_cli(target,flags+["-f","json"]))==d.to_json()
        assert json.loads(wire.call_cli(base,flags+["-f","json"]))==d.to_json()
        if row["id"] in ("dl-3100","blank"):
            assert wire.call_cli(target,flags).rstrip("\n")==wire.call_cli(base,flags).rstrip("\n")==d.to_text()
            text_calls.append(("describe_image",dict(source=f,**opts,format="text")));text_expected.append(d.to_text())
        calls.append(("describe_image",dict(source=f,**opts,format="json")));expected.append(d.to_json())
for strict in (False,True):
    tools,response,_=wire.session(target,calls,strict=strict)
    _,base_response,_=wire.session(base,calls,strict=strict)
    assert base_response==response
    assert [wire.payload(x) for x in response]==expected
    if strict:
        schema=next(t["outputSchema"] for t in tools if t["name"]=="describe_image")
        for r,e in zip(response,expected):
            assert r["structuredContent"]==e;jsonschema.validate(e,schema)
_,r,_=wire.session(target,text_calls);_,r0,_=wire.session(base,text_calls)
assert r==r0
assert [x["content"][0]["text"] for x in r]==text_expected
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
receipt={"installed_version":blindsight.__version__,"identical_wheel_entries":entries,"ocr_python_cli_base_candidate":len(calls),"normal_strict_mcp_base_candidate_exact":len(calls)*2,"strict_schema_validations":len(calls),"mcp_text_exact":len(text_calls),"archived_geometry_exact":len(probes)*4,"archived_descriptors_exact":len(history)}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt)
