"""Prove optional recipe endpoints and unchanged installed production package."""
import gzip,importlib.util,json,sys,hashlib,zipfile,tempfile,subprocess,os
from pathlib import Path
import jsonschema
import blindsight
from primary_proxy import convert
from blindsight.mcp_server import _extract_from_source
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
chosen=[r for r in rows if r["origin"]=="actual-camera" or r["file"] in (
    "alpha-transparency.heic","orientation-6.heic","thumbnail-embedded.heic","multi-image-burst.heic","local-primary-second.heic")]
modules=["stats","colors"];calls=[];expected=[];negative=[];text_calls=[];text_expected=[]
crops=0;direct=0;plain_cli_refusals=0;registered_cli=0
with tempfile.TemporaryDirectory() as tmp:
    for row in chosen:
        source=fixtures/row["file"];p=Path(tmp)/(source.stem+".png")
        assert hashlib.sha256(source.read_bytes()).hexdigest()==row["sha256"]
        scope=convert(source,p,allow_collection=row["kind"]=="collection")
        py=blindsight.extract(str(p),modules=modules)
        d=blindsight.extract(str(source),modules=modules)
        assert d.to_json()["modules"]==py.to_json()["modules"];direct+=1
        flags=[str(p),"-m","stats,colors"]
        assert json.loads(wire.call_cli(target,flags+["-f","json"]))==py.to_json()
        assert json.loads(wire.call_cli(base,flags+["-f","json"]))==py.to_json()
        if row["file"] in ("sewing-threads.heic","alpha-transparency.heic","local-primary-second.heic"):
            assert wire.call_cli(target,flags).rstrip("\n")==py.to_text()
            text_calls.append(("describe_image",{"source":str(p),"modules":modules,"format":"text"}));text_expected.append(py.to_text())
            # Native CLI wrapper is explicit caller-controlled registration, not normal CLI support.
            reg="import pillow_heif; pillow_heif.register_heif_opener(thumbnails=False,depth_images=False,aux_images=False,decode_threads=1); from blindsight.cli import main; raise SystemExit(main())"
            e=dict(os.environ,PYTHONPATH=str(target)+os.pathsep+str(base.parent/"optional"),OMP_THREAD_LIMIT="1")
            raw=subprocess.check_output([sys.executable,"-c",reg,str(source),"-m","stats,colors","-f","json"],env=e,text=True)
            assert json.loads(raw)==d.to_json();registered_cli+=1
        for env in (base,target):
            res=subprocess.run([str(env/"bin/blindsight"),str(source),"-m","stats,colors","-f","json"],env=wire.env(env),capture_output=True,text=True)
            assert res.returncode and not res.stdout
            plain_cli_refusals+=1
        a0={"source":str(p),"modules":modules,"format":"json"}
        calls.append(("describe_image",a0));expected.append(py.to_json())
        box=(.25,.25,.75,.75);coords=dict(zip(("x0","y0","x1","y1"),box))
        dd=_extract_from_source(str(p),modules=modules,crop=box)
        dr=_extract_from_source(str(source),modules=modules,crop=box)
        assert dd.to_json()["modules"]==dr.to_json()["modules"]
        assert dd.region["box_pixels"]==dr.region["box_pixels"]
        calls.append(("inspect_region",a0|coords));expected.append(dd.to_json());crops+=1
        neg=a0|{"source":str(source)}
        negative.extend([("describe_image",neg),("inspect_region",neg|coords)])
    for strict in (False,True):
        tools,response,_=wire.session(target,calls+negative,strict=strict)
        _,base_response,_=wire.session(base,calls+negative,strict=strict)
        assert response==base_response
        schemas={t["name"]:t.get("outputSchema") for t in tools}
        for (name,_),r,e in zip(calls,response,expected):
            assert wire.payload(r)==e==r["structuredContent"]
            if strict:jsonschema.validate(e,schemas[name])
        assert all(x["isError"] and "structuredContent" not in x for x in response[len(calls):])
    _,r,_=wire.session(target,text_calls);_,r0,_=wire.session(base,text_calls)
    assert r==r0 and [x["content"][0]["text"] for x in r]==text_expected
# Exact ordinary defaults remain unchanged, no HEIF plugin loaded in these entry points.
ex=HERE.parents[1]/"examples";defaults=[ex/"images"/"receipt.png",ex/"images"/"qr_code.png",ex/"display-coordinates"/"order-encoded.jpg"]
for p in defaults:
    assert wire.call_cli(target,[p,"-f","json"])==wire.call_cli(base,[p,"-f","json"])
    assert wire.call_cli(target,[p])==wire.call_cli(base,[p])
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
receipt={"installed_version":blindsight.__version__,"identical_wheel_entries":entries,
         "registered_python_primary_proxy_exact":direct,"manual_registered_cli_exact":registered_cli,
         "regular_cli_base_candidate_refusals":plain_cli_refusals,"proxy_cli_base_candidate_exact":len(chosen),
         "proxy_native_crops_exact":crops,"normal_strict_mcp_proxy_successes":len(calls)*2,
         "normal_strict_mcp_plain_heif_errors":len(negative)*2,"strict_schema_validations":len(calls),
         "mcp_proxy_text_exact":len(text_calls),"legacy_default_json_text_exact":len(defaults),
         "archived_geometry_exact":len(probes)*4,"archived_descriptors_exact":len(history)}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt)
