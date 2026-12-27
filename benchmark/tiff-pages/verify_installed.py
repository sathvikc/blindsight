"""Fresh-wheel public entry points, page-local crop schema and historical parity."""
import gzip
import importlib.util
import json
import sys
from pathlib import Path
import subprocess

import jsonschema
import blindsight
from blindsight.mcp_server import _extract_from_source

HERE=Path(__file__).resolve().parent
base,target,original,controls,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/'region-retention'/'verify.py')
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
positive=[];negative=[]
for row in json.loads((HERE/'real-frozen.json').read_text()):
    positive.append((original/(row['id']+'.tif'),row['index']))
for row in json.loads((HERE/'controls-frozen.json').read_text()):
    if 'negative' in row:negative.append((controls/row['file'],row['index']))
    else:positive.append((controls/row['file'],row['index']))
for f in ('papyrus','form'):negative.append((original/(f+'.tif'),0))
for f in ('g4','deflate'):negative.append((controls/(f+'-truncated-code.tif'),1))
calls=[];expected=[];text_calls=[];text_expected=[]
modules=['colors','indexed_color']
for f,i in positive:
    args={'source':str(f),'page_index':i,'modules':modules,'format':'json'}
    d=blindsight.extract(str(f),modules=modules,page_index=i)
    cli=[f,'--page-index',str(i),'-m',','.join(modules)]
    assert json.loads(wire.call_cli(target,cli+['-f','json']))==d.to_json()
    assert wire.call_cli(target,cli).rstrip('\n')==d.to_text()
    calls.append(('describe_image',args));expected.append(d.to_json())
    text_calls.append(('describe_image',args|{'format':'text'}));text_expected.append(d.to_text())
    crop_args={'x0':.2,'y0':.18,'x1':.8,'y1':.74}
    c=_extract_from_source(str(f),modules=modules,page_index=i,crop=tuple(crop_args.values()))
    assert c.region['page_index']==i and c.source_page==d.source_page
    calls.append(('inspect_region',args|crop_args));expected.append(c.to_json())
    text_calls.append(('inspect_region',args|crop_args|{'format':'text'}));text_expected.append(c.to_text())
    print("installed CLI",f.name,i,flush=True)
neg_calls=[]
for f,i in negative:
    r=subprocess.run([str(target/'bin/blindsight'),str(f),'--page-index',str(i),'-m','colors'],env=wire.env(target),capture_output=True,text=True)
    assert r.returncode!=0 and not r.stdout.strip(),(f,i,r.stdout,r.stderr)
    for name in ('describe_image','inspect_region','read_text'):
        a={'source':str(f),'page_index':i}
        if name!='read_text':a|={'modules':['colors'],'format':'json'}
        if name=='inspect_region':a|={'x0':.1,'y0':.1,'x1':.9,'y1':.9}
        neg_calls.append((name,a))
for strict in (False,True):
    tools,replies,_=wire.session(target,calls,strict=strict)
    assert [wire.payload(x) for x in replies]==expected
    if strict:
        schemas={tool['name']:tool['outputSchema'] for tool in tools if 'outputSchema'in tool}
        for (name,_),r,e in zip(calls,replies,expected):
            assert r['structuredContent']==e
            jsonschema.validate(e,schemas[name])
    _,replies,_=wire.session(target,neg_calls,strict=strict)
    assert all(x['isError'] and 'structuredContent' not in x for x in replies)
    print('MCP',strict,'JSON + negatives exact',flush=True)
_,replies,_=wire.session(target,text_calls)
assert [x['content'][0]['text'] for x in replies]==text_expected
# Older negotiated protocols retain JSON text on selected page/crop.
for version in ('2024-11-05','2025-03-26'):
    _,replies,_=wire.session(target,calls[:2],version)
    assert [wire.payload(x) for x in replies]==expected[:2]
# Real page read_text independently tested against archival measured OCR.
read_args={'source':str(original/'arene.tif'),'page_index':50,'include_positions':True}
_,read,_=wire.session(target,[('read_text',read_args)])
assert not read[0]['isError'] and 'TIFF main-directory index 50' in read[0]['content'][0]['text'] and 'confidence:' in read[0]['content'][0]['text']
# Default TIFF and other existing image behaviors through actual installed wheel.
ex=HERE.parents[1]/'examples';img=ex/'images'
defaults=[(original/'arene.tif',['colors','regions','indexed_color']),
          (original/'chevalier.tif',['colors','regions']),
          (original/'sample.tif',['colors','regions']),
          (controls/'mixed-le.tif',['colors','regions']),
          (img/'receipt.png',None),(img/'qr_code.png',None),(img/'landscape.jpg',None),
          (img/'bar_chart.png',None),(ex/'animation-frames/status.gif',['stats','colors']),
          (ex/'display-coordinates/order-encoded.jpg',['stats','colors'])]
dcalls=[];dexpected=[]
for f,selection in defaults:
    args={'source':str(f),'format':'json'}
    argv=[f]
    if selection is not None:args['modules']=selection;argv+=['-m',','.join(selection)]
    d=blindsight.extract(str(f),modules=selection)
    assert d.source_page is None
    assert json.loads(wire.call_cli(target,argv+['-f','json']))==d.to_json()==json.loads(wire.call_cli(base,argv+['-f','json']))
    assert wire.call_cli(target,argv).rstrip('\n')==wire.call_cli(base,argv).rstrip('\n')==d.to_text()
    dcalls.append(('describe_image',args));dexpected.append(d.to_json())
_,replies,_=wire.session(target,dcalls);_,old,_=wire.session(base,dcalls)
assert replies==old and [wire.payload(x) for x in replies]==dexpected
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
report={'version':blindsight.__version__,'installed_python_cli_text_json_exact':len(positive),
        'installed_cli_explicit_refusals':len(negative),'normal_strict_mcp_json_exact':len(calls)*2,
        'strict_schema_validations':len(calls),'normal_mcp_text_exact':len(text_calls),
        'older_negotiated_json_text_exact':4,'normal_strict_mcp_negative_refusals':len(neg_calls)*2,
        'archival_read_text_page_notice':1,'unchanged_default_python_cli_mcp_exact':len(defaults),
        'archived_geometry_exact':len(probes)*4,'archived_descriptors_exact':len(history)}
out.write_text(json.dumps(report,indent=2)+'\n');print(report)
