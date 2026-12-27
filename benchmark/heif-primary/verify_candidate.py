"""Verify candidate fail-closed direct registered HEIF, exact proxies and archives."""
import gzip,importlib.util,json,sys,hashlib,zipfile,tempfile,subprocess,os
from pathlib import Path
from unittest.mock import patch
import jsonschema,numpy as np
from PIL import Image
import pillow_heif
import blindsight
from primary_proxy import convert
from blindsight.mcp_server import _extract_from_source
from blindsight.image_relation import locate_image
from blindsight.image_changes import compare_images
from blindsight.image_occurrences import find_occurrences
from blindsight.viewport_overlap import measure_viewport_overlap
from blindsight.color_regions import measure_color_regions
from blindsight.context import load_context

HERE=Path(__file__).resolve().parent
base,target,fixtures,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
wa,wb=[zipfile.ZipFile(next((base.parent/d).glob("*.whl"))) for d in ("base-wheel","candidate-wheel")]
def members(w):
    return {n.split("/",1)[-1] if ".dist-info/" in n else n:w.read(n) for n in w.namelist()}
a,b=members(wa),members(wb);assert a.keys()==b.keys()
wheel_entries=len(a)
changed=[n for n in a if a[n]!=b[n]]
assert set(changed)=={"blindsight/__init__.py","blindsight/context.py","blindsight/image_occurrences.py","blindsight/viewport_overlap.py","METADATA","RECORD"}
rows=json.loads((HERE/"frozen.json").read_text())
before={r["file"]:r for r in json.loads((HERE/"results.json").read_text())}
modules=["stats","colors"];raw_refusals=proxy_count=malformed_refusals=0;direct_pair=0;decoder_load_checks=0
chosen=[r for r in rows if r["origin"]=="actual-camera" or r["file"] in (
    "alpha-transparency.heic","orientation-6.heic","thumbnail-embedded.heic","multi-image-burst.heic","local-primary-second.heic")]
chosen_names={r["file"] for r in chosen}
calls=[];expected=[];negative=[];registered_negative=[];text_calls=[];text_expected=[]
plain_cli_refusals=registered_cli=0;crop_count=0
message="direct HEIF/HEIC decoding is unsupported"
def must_refuse(fn,match=message):
    try:fn()
    except ValueError as e:assert match in str(e),str(e)
    else:raise AssertionError("unexpected direct acceptance")
def registered_session(calls,strict):
    register="import pillow_heif; pillow_heif.register_heif_opener(thumbnails=False,depth_images=False,aux_images=False,decode_threads=1); from blindsight.mcp_server import main; raise SystemExit(main())"
    frames=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"heif-registered","version":"1"}}},
            {"jsonrpc":"2.0","method":"notifications/initialized"},
            {"jsonrpc":"2.0","id":2,"method":"tools/list"}]
    for i,(name,opts) in enumerate(calls,3):
        frames.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":name,"arguments":opts}})
    env=wire.env(target,strict);env["PYTHONPATH"]=str(target)+os.pathsep+str(base.parent/"optional")
    proc=subprocess.run([sys.executable,"-c",register],input="".join(json.dumps(f)+"\n" for f in frames),text=True,capture_output=True,env=env,check=True,timeout=180)
    replies=[json.loads(line)["result"] for line in proc.stdout.splitlines()]
    assert len(replies)==len(calls)+2
    return replies[1]["tools"],replies[2:]
pillow_heif.register_heif_opener(thumbnails=False,depth_images=False,aux_images=False,decode_threads=1)
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    for row in rows:
        src=fixtures/row["file"];old=before[row["file"]]
        assert hashlib.sha256(src.read_bytes()).hexdigest()==row["sha256"]
        if old.get("proxy_raw_rgba_exact") is not True:
            try:convert(src,tmp/"invalid.png",allow_collection=True)
            except Exception:malformed_refusals+=1
            else:raise AssertionError("unexpected proxy acceptance")
            continue
        p=tmp/(src.stem+".png")
        scope=convert(src,p,allow_collection=row["kind"]=="collection")
        with Image.open(p) as im:
            assert hashlib.sha256(np.asarray(im.convert("RGBA")).tobytes()).hexdigest()==old["decoder_rgba_sha256"]
            assert not im.info
        proxy_count+=1
        # No pixel decoding by BlindSight after a registered decoder identifies HEIF.
        from pillow_heif.as_plugin import HeifImageFile
        with patch.object(HeifImageFile,"load",side_effect=AssertionError("unexpected direct decode")):
            must_refuse(lambda:blindsight.extract(str(src),modules=modules))
            must_refuse(lambda:_extract_from_source(str(src),modules=modules,crop=(.1,.1,.9,.9)))
            decoder_load_checks+=2
        raw_refusals+=2
        if row["file"] not in chosen_names:
            p.unlink()
            continue
        desc=blindsight.extract(str(p),modules=modules)
        flags=[str(p),"-m","stats,colors"];raw_flags=[str(src),"-m","stats,colors","-f","json"]
        assert json.loads(wire.call_cli(target,flags+["-f","json"]))==desc.to_json()
        assert json.loads(wire.call_cli(base,flags+["-f","json"]))==desc.to_json()
        for env in (base,target):
            rr=subprocess.run([str(env/"bin/blindsight"),*raw_flags],env=wire.env(env),capture_output=True,text=True)
            assert rr.returncode and not rr.stdout
            plain_cli_refusals+=1
        reg="import pillow_heif; pillow_heif.register_heif_opener(thumbnails=False,depth_images=False,aux_images=False,decode_threads=1); from blindsight.cli import main; raise SystemExit(main())"
        env=wire.env(target);env["PYTHONPATH"]=str(target)+os.pathsep+str(base.parent/"optional")
        rr=subprocess.run([sys.executable,"-c",reg,*raw_flags],env=env,capture_output=True,text=True)
        assert rr.returncode and message in rr.stderr and not rr.stdout
        registered_cli+=1
        a0={"source":str(p),"modules":modules,"format":"json"}
        calls.append(("describe_image",a0));expected.append(desc.to_json())
        box=(.25,.25,.75,.75);coords=dict(zip(("x0","y0","x1","y1"),box))
        dd=_extract_from_source(str(p),modules=modules,crop=box)
        calls.append(("inspect_region",a0|coords));expected.append(dd.to_json());crop_count+=1
        neg=a0|{"source":str(src)};negative.extend([("describe_image",neg),("inspect_region",neg|coords)])
        registered_negative.extend([("describe_image",neg),("read_text",{"source":str(src),"format":"json"}),("inspect_region",neg|coords)])
        if row["file"] in ("sewing-threads.heic","alpha-transparency.heic","local-primary-second.heic"):
            assert wire.call_cli(target,flags).rstrip("\n")==desc.to_text()
            text_calls.append(("describe_image",a0|{"format":"text"}));text_expected.append(desc.to_text())
        if row["file"] in ("orientation-6.heic","multi-image-burst.heic"):
            for op,name,qkey,rkey in [(locate_image,"locate_image","query","reference"),(compare_images,"compare_images","query","reference"),(find_occurrences,"find_occurrences","query","reference"),(measure_viewport_overlap,"measure_viewport_overlap","first","second")]:
                for q,r in ((src,p),(p,src)):
                    must_refuse(lambda:op(str(q),str(r)))
                    direct_pair+=1
                    registered_negative.append((name,{qkey:str(q),rkey:str(r),"format":"json"}))
            color=measure_color_regions(str(src),"#ffffff",tolerance=0,min_pixels=1)
            assert color["status"]=="abstain" and color["reason"]=="unsupported_format"
            for opts in ({"coordinate_frame":"display"},{"color_mode":"icc-srgb"},{"frame_index":1}):
                try:blindsight.extract(str(src),modules=modules,**opts)
                except ValueError:pass
                else:raise AssertionError("explicit unsupported mode accepted")
    # Misleading filename alone is not a reason to refuse JPEG.
    jpeg=fixtures/"jpeg-with-heic-extension.heic"
    assert blindsight.extract(str(jpeg),modules=modules).get("stats").available
    assert wire.call_cli(target,[jpeg,"-m","stats,colors","-f","json"])==wire.call_cli(base,[jpeg,"-m","stats,colors","-f","json"])
    for strict in (False,True):
        tools,replies,_=wire.session(target,calls+negative,strict=strict)
        _,old_replies,_=wire.session(base,calls+negative,strict=strict)
        assert replies==old_replies
        schemas={t["name"]:t.get("outputSchema") for t in tools}
        for (name,_),r,e in zip(calls,replies,expected):
            assert wire.payload(r)==e==r["structuredContent"]
            if strict:jsonschema.validate(e,schemas[name])
        assert all(r["isError"] and "structuredContent" not in r for r in replies[len(calls):])
        _,replies=registered_session(registered_negative+calls[:2],strict)
        for r in replies[:len(registered_negative)]:
            assert r["isError"] and "structuredContent" not in r and message in r["content"][0]["text"],r
        assert [wire.payload(r) for r in replies[len(registered_negative):]]==expected[:2]
    _,r,_=wire.session(target,text_calls);_,r0,_=wire.session(base,text_calls)
    assert r==r0 and [x["content"][0]["text"] for x in r]==text_expected
ex=HERE.parents[1]/"examples";defaults=[ex/"images"/"receipt.png",ex/"images"/"qr_code.png",ex/"display-coordinates"/"order-encoded.jpg"]
defaults.append(HERE.parents[1]/"tests"/"fixtures"/"avif"/"colors-animated-8bpc.avif")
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
receipt={"installed_version":blindsight.__version__,"wheel_entries":wheel_entries,"changed_wheel_entries":changed,
         "proxy_rgba_hash_exact":proxy_count,"registered_python_overview_crop_refusals":raw_refusals,
         "registered_predecode_refusals":decoder_load_checks,"registered_pairwise_refusals":direct_pair,
         "malformed_or_mislabeled_proxy_refusals":malformed_refusals,"ordinary_cli_base_candidate_refusals":plain_cli_refusals,
         "registered_cli_refusals":registered_cli,"proxy_cli_base_candidate_exact":len(chosen),
         "proxy_native_crops":crop_count,"normal_strict_mcp_proxy_successes":len(calls)*2,
         "normal_strict_mcp_ordinary_errors_exact":len(negative)*2,
         "normal_strict_registered_mcp_refusals":len(registered_negative)*2,
         "normal_strict_registered_mcp_proxy_successes":4,"strict_schema_validations":len(calls),
         "mcp_proxy_text_exact":len(text_calls),"legacy_default_json_text_exact":len(defaults),
         "archived_geometry_exact":len(probes)*4,"archived_descriptors_exact":len(history)}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt)
