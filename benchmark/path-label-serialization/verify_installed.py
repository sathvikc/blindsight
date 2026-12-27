"""Actual installed CLI, MCP, historical geometry and default parity."""
from pathlib import Path
import base64,gzip,importlib.util,json,os,sys,tempfile,shutil
from PIL import Image
import blindsight
import jsonschema
from exercise import run
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
base,target,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
# Re-run actual candidate Python filesystem-path evidence outside checkout.
r=run();frozen=json.loads((HERE/"candidate.json").read_text())
assert r==frozen
examples=[ROOT/"examples/images"/x for x in ("qr_code.png","receipt.png","app_ui.png")]
examples.append(ROOT/"examples/display-coordinates/order-encoded.jpg")
for p in examples:
    assert wire.call_cli(base,[p,"-f","json"])==wire.call_cli(target,[p,"-f","json"])
    assert wire.call_cli(base,[p])==wire.call_cli(target,[p])
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);old=Path.cwd();os.chdir(root)
    try:
        Path("images").mkdir()
        filename="images/é 雪 [quote'].png";shutil.copyfile(examples[0],filename)
        label="./images//é 雪 [quote'].png"
        p=Path("pages.tif")
        Image.new("L",(20,15),35).save(p,save_all=True,append_images=[Image.new("RGB",(24,16),(10,80,200))])
        explicit=[
          [label,"-m","stats,colors"],
          ["./pages.tif","--page-index","1","-m","stats,colors"],
          [ROOT/"examples/animation-frames/status.gif","--frame-index","2","-m","stats,colors"],
          [examples[-1],"--coordinate-frame","display","-m","stats,colors"],
        ]
        for args in explicit:
            assert wire.call_cli(base,args+["-f","json"])==wire.call_cli(target,args+["-f","json"])
            assert wire.call_cli(base,args)==wire.call_cli(target,args)
        uri="data:image/png;base64,"+base64.b64encode(Path(filename).read_bytes()).decode()
        bare=uri.split(",",1)[1]
        args={"modules":["stats","colors"],"format":"json"}
        calls=[
          ("describe_image",args|{"source":label}),
          ("describe_image",args|{"source":uri}),
          ("describe_image",args|{"source":bare}),
          ("inspect_region",args|{"source":label,"x0":.1,"y0":.2,"x1":.9,"y1":.8}),
          ("describe_image",args|{"source":"./pages.tif","page_index":1}),
          ("describe_image",args|{"source":str(ROOT/"examples/animation-frames/status.gif"),"frame_index":2}),
          ("describe_image",args|{"source":str(examples[-1]),"coordinate_frame":"display"}),
          ("read_text",{"source":label}),
        ]
        for ver,strict in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
            _,a,_=wire.session(base,calls,ver,strict)
            tools,b,_=wire.session(target,calls,ver,strict)
            assert a==b
            assert [wire.payload(x)["source"] for x in b[:3]]==[label,"<data URI>","<base64 image>"]
            if strict:
                schemas={x["name"]:x["outputSchema"] for x in tools if "outputSchema" in x}
                for (name,_),reply in zip(calls,b):
                    if name in schemas:
                        jsonschema.validate(reply["structuredContent"],schemas[name])
                        assert wire.payload(reply)==reply["structuredContent"]
                    else:
                        assert name=="read_text" and not reply["isError"]
                        assert reply["content"][0]["text"].startswith(f"source: {label}\n")
        text_calls=[(name,options|{"format":"text"} if name!="read_text" else options) for name,options in calls]
        _,a,_=wire.session(base,text_calls);_,b,_=wire.session(target,text_calls);assert a==b
    finally:os.chdir(old)
# Unchanged pairwise outputs on existing examples (separate from extraction).
ex=ROOT/"examples";view=ex/"viewport-overlap";im=ex/"images"
paircalls=[
 ("locate_image",{"query":str(im/"qr_code.png"),"reference":str(im/"qr_code.png"),"format":"json"}),
 ("compare_images",{"query":str(im/"qr_code.png"),"reference":str(im/"qr_code.png"),"format":"json"}),
 ("find_occurrences",{"query":str(im/"qr_code.png"),"reference":str(im/"qr_code.png"),"format":"json"}),
 ("measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png"),"format":"json"}),
 ("measure_color_regions",{"source":str(im/"qr_code.png"),"color":"#ffffff","format":"json"}),
]
_,a,_=wire.session(base,paircalls);_,b,_=wire.session(target,paircalls);assert a==b
# Re-run historical map/retention and descriptor archive.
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
receipt={"installed_version":blindsight.__version__,"python_frozen_exact":len(frozen["cases"]),
         "legacy_default_cli_json_text_pairs":len(examples),"explicit_cli_json_text_pairs":len(explicit),
         "four_mcp_modes_exact":len(calls)*4,"strict_schema_validations":len(calls)-1,
         "mcp_text_exact":len(text_calls),"pairwise_color_mcp_exact":len(paircalls),
         "historical_geometry_exact":len(probes)*4,"historical_descriptor_exact":len(history)}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt)
