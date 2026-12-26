"""Recheck calibrated color evidence on a fresh wheel and historical public outputs."""
import gzip,hashlib,importlib.util,json,sys
from pathlib import Path
import jsonschema
import blindsight

HERE=Path(__file__).resolve().parent
target,fixture,out=map(lambda p:Path(p).resolve(),sys.argv[1:4])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location('wire',HERE.parent/'region-retention/verify.py')
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
frozen=json.loads((HERE/'freeze.json').read_text())
sources={s['id']:s for s in frozen['sources']}
keys=dict.fromkeys((c['source'],c['color']) for c in frozen['cases'] if c['declared']=='linear-solid')
calls=[]
for source,color in keys:
    f=fixture/(source+'.png')
    assert hashlib.sha256(f.read_bytes()).hexdigest()==sources[source]['raster_sha256']
    py=blindsight.measure_color_regions(f,color,tolerance=8,min_pixels=4)
    cli=json.loads(wire.call_cli(target,[f,'--measure-color',color,'--color-tolerance',8,'--color-min-pixels',4,'-f','json']))
    assert cli==py
    calls.append(('measure_color_regions',dict(source=str(f),color=color,tolerance=8,min_pixels=4,format='json'),py))
for strict in (False,True):
    tools,replies,_=wire.session(target,[(n,a) for n,a,_ in calls],strict=strict)
    schemas={t['name']:t.get('outputSchema') for t in tools}
    for (name,_,res),reply in zip(calls,replies):
        assert wire.payload(reply)==res==reply['structuredContent']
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
report={'version':blindsight.__version__,'unique_color_queries':len(calls),'python_cli_exact':len(calls),'normal_strict_mcp_exact':len(calls)*2,'strict_schema_validations':len(calls),'archived_geometry_exact':len(probes)*4,'archived_descriptors_exact':len(history)}
out.write_text(json.dumps(report,indent=2)+'\n')
print(out.read_text())
