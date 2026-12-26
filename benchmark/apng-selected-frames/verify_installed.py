"""Verify exact installed selected-frame pixels, metadata and real transports."""
from __future__ import annotations
from hashlib import sha256
import gzip,importlib.util,json,os,subprocess,sys,tempfile,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
import blindsight
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
A,B,BASE_WHEEL,NEW_WHEEL,RAW,CONTROLS,OUT=map(lambda x:Path(x).resolve(),sys.argv[1:8])
assert blindsight.__version__=="0.28.0" and str(B) in blindsight.__file__
spec=importlib.util.spec_from_file_location("old_verify",HERE.parent/"region-retention/verify.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
def wheel(path):
    with zipfile.ZipFile(path) as z:return {k:sha256(z.read(k)).hexdigest() for k in z.namelist() if k.startswith("blindsight/")}
a,b=wheel(BASE_WHEEL),wheel(NEW_WHEEL)
changed=sorted(k for k in a.keys()&b.keys() if a[k]!=b[k]);added=sorted(b.keys()-a.keys());assert not a.keys()-b.keys()
assert added==["blindsight/apng.py"]
assert changed==sorted(["blindsight/__init__.py","blindsight/animation.py","blindsight/cli.py","blindsight/context.py","blindsight/mcp_server.py"])
manifest=json.loads((HERE/"freeze.json").read_text())
def matte(a):
    v=a.astype(np.uint32);return ((v[:,:,:3]*v[:,:,3:4]+255*(255-v[:,:,3:4])+127)//255).astype(np.uint8)
def ff(path,n,w,h):
    cmd=["ffmpeg","-v","error","-threads","1","-ignore_loop","1","-i",str(path),"-frames:v",str(n),"-fps_mode","passthrough","-f","rawvideo","-pix_fmt","rgba","-"]
    return np.frombuffer(subprocess.run(cmd,capture_output=True,check=True).stdout,np.uint8).reshape(n,h,w,4)
call=[];expected=[];checkrows=[]
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp);reference=tmp/"white.png";rcrop=tmp/"crop.png"
    for record in manifest["real"]+manifest["controls"]:
        source=(RAW if record["kind"]=="published" else CONTROLS)/(record["id"]+".png")
        raw=source.read_bytes();assert sha256(raw).hexdigest()==record["sha256"]
        meta=record["metadata"];w,h=meta["size"];poster=int(meta["poster"])
        supported=[case for case in record["cases"] if case["index"]>0 and case["expected"]!="refuse"]
        if not supported:continue
        if record["id"]=="poster":
            # Independent literal clear-canvas poster control; FFmpeg refused
            # its legal first animation rectangle. Chrome white hash agrees.
            r0=np.zeros((h,w,4),np.uint8);r0[4:16,4:18]=[255,32,12,127]
            r1=np.zeros((h,w,4),np.uint8);r1[24:35,28:43]=[20,220,0,255]
            ref_frames=[r0,r1]
        else:ref_frames=ff(source,max(c["index"] for c in supported)-poster+1,w,h)
        for c in supported:
            index=c["index"];ref=ref_frames[index-poster];white=matte(ref)
            assert sha256(white.tobytes()).hexdigest()==c["reference"]["white_rgb"]
            ctx=load_context(str(source),composite_alpha=True,frame_index=index)
            assert sha256(np.asarray(ctx.visual_pil.convert("RGB")).tobytes()).hexdigest()==c["reference"]["white_rgb"]
            actual=np.asarray(ctx.pil.convert("RGBA")).copy();actual[actual[:,:,3]==0]=0
            assert sha256(actual.tobytes()).hexdigest()==c["reference"]["rgba_zero_hidden"]
            scope=ctx.source_frame
            assert scope["decoder_frame_index"]==index and scope["animation_frame_index"]==index-poster
            assert scope["duration_ms"]==c["duration_ms"] and scope["loop_field"]==meta["loop"]
            assert scope["decoder_frame_count"]==meta["count"]+poster and scope["has_default_image"]==meta["poster"]
            Image.fromarray(white).save(reference)
            modules=["stats","colors"]
            d=blindsight.extract(str(source),modules=modules,frame_index=index).to_json()
            assert d["source_frame"]==scope and d["modules"]==blindsight.extract(str(reference),modules=modules).to_json()["modules"]
            cli=json.loads(old.call_cli(B,[source,"--frame-index",index,"-m","stats,colors","-f","json"]))
            assert cli==d
            params={"source":str(source),"modules":modules,"frame_index":index,"format":"json"}
            call.append(("describe_image",params));expected.append(d)
            crop=(.125,.2,.75,.8);box=[round(v*s) for v,s in zip(crop,(w,h,w,h))]
            assert box[2]-box[0]>=4 and box[3]-box[1]>=4
            Image.fromarray(white[box[1]:box[3],box[0]:box[2]]).save(rcrop)
            cropped=_extract_from_source(str(source),modules=modules,crop=crop,frame_index=index).to_json()
            assert cropped["source_frame"]==scope and cropped["modules"]==blindsight.extract(str(rcrop),modules=modules).to_json()["modules"]
            assert cropped["region"]["box_pixels"]==box
            call.append(("inspect_region",params|dict(zip(("x0","y0","x1","y1"),crop))));expected.append(cropped)
            checkrows.append({"source":record["id"],"index":index,"rgba_and_white_exact":True,"scope_exact":True,"python_cli_exact":True,"crop_modules_exact":True})
            ctx.pil.close()
            print(record["id"],index,"verified",flush=True)
# All selected cases through real modern native and strict JSON MCP.
for strict in (False,True):
    cs=[(name,{k:v for k,v in args.items() if k!="format"} if strict else args) for name,args in call]
    tools,replies,_=old.session(B,cs,"2025-06-18",strict)
    for got,exp in zip(replies,expected):
        assert old.payload(got)==exp
        assert got["structuredContent"]==exp
# Archived old geometry, descriptor examples and 11 tool reply pairs.
archive=old.old_archive_requests()
registrations=json.loads((HERE.parent/"region-retention/registrations.json").read_text())
rm=json.loads((HERE.parent/"region-retention/manifest.json").read_text())
vr=json.loads((HERE.parent/"region-retention/verification.json").read_text())["cases"]
retention=[]
for pair,r in zip(rm["pairs"],registrations):
    for roi in pair["regions"]:
        w,h=pair["reference_size"];box=[v/d for v,d in zip(roi["reference_box_pixels"],[w,h,w,h])]
        exp=next(v["result"] for v in vr if v["pair"]==pair["id"] and v["region"]==roi["id"])
        retention.append(({"location":r["existing_location"],"region":box,"format":"json"},exp))
geos=[("map_region",req,exp) for req,exp in archive]+[("measure_region_retention",req,exp) for req,exp in retention]
def normalize_tools(tools):
    # Only descriptive text on the existing frame_index argument changed.
    raw=json.dumps(tools)
    return raw.replace("Decoder frame index; later GIF/WebP and strict APNG. APNG index 0 may be a fallback image.","Decoder frame index; later GIF/WebP only. APNG index 0 may be a fallback image.")
geo_count=0
for version,strict in [(v,False) for v in old.PROTOCOLS]+[(old.PROTOCOLS[-1],True)]:
    cs=[(name,{k:v for k,v in req.items() if k!="format"} if strict else req) for name,req,_ in geos]
    ta,ra,_=old.session(A,cs,version,strict);tb,rb,_=old.session(B,cs,version,strict)
    assert normalize_tools(ta)==normalize_tools(tb) and ra==rb
    for (_,_,exp),reply in zip(geos,rb):assert old.payload(reply)==exp
    geo_count+=len(cs)
ex=ROOT/"examples";img=ex/"images";view=ex/"viewport-overlap"
hs=[
 ("receipt","describe_image",{"source":str(img/"receipt.png"),"modules":["ocr","tables"],"ocr_order":"engine"}),
 ("qr","describe_image",{"source":str(img/"qr_code.png"),"modules":["codes"]}),
 ("diagram","describe_image",{"source":str(ex/"scoped-diagram/whole.png"),"modules":["diagram","containment","scoped_diagram"]}),
 ("animation","describe_image",{"source":str(ex/"animation-frames/status.gif"),"modules":["stats","colors"],"frame_index":2}),
 ("oriented","describe_image",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display"}),
 ("crop-display","inspect_region",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display","x0":.1,"y0":.1,"x1":.9,"y1":.75}),
 ("viewport-positive","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
 ("viewport-identical","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"first.png")})]
hist=json.load(gzip.open(HERE.parent/"mcp-structured-evidence/frozen-results.json.gz","rt"))
cs=[(tool,params|{"format":"json"}) for _,tool,params in hs]
_,ra,_=old.session(A,cs);_,rb,_=old.session(B,cs);assert ra==rb
for (name,_,params),reply in zip(hs,rb):
    actual=old.payload(reply)
    if "source" in params:actual["source"]=actual["source"].replace(params["source"],Path(params["source"]).name,1)
    assert actual==hist[name]["data"],name
old_calls=[
 ("describe_image",{"source":str(img/"receipt.png"),"modules":["stats","ocr"]}),
 ("read_text",{"source":str(img/"receipt.png")}),
 ("inspect_region",{"source":str(img/"receipt.png"),"x0":.1,"y0":.1,"x1":.9,"y1":.9,"modules":["stats"]}),
 ("locate_image",{"query":str(view/"first.png"),"reference":str(view/"first.png")}),
 ("compare_images",{"query":str(view/"first.png"),"reference":str(view/"first.png")}),
 ("find_occurrences",{"query":str(view/"first.png"),"reference":str(view/"first.png")}),
 ("measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
 ("measure_color_regions",{"source":str(img/"receipt.png"),"color":"#ffffff"}),
 ("map_region",{k:v for k,v in archive[0][0].items() if k!="format"}),
 ("measure_region_retention",{k:v for k,v in retention[0][0].items() if k!="format"}),
 ("capabilities",{})]
n=0
for version,strict in [(v,False) for v in old.PROTOCOLS]+[(old.PROTOCOLS[-1],True)]:
    for fmt in ("json",) if strict else ("text","json"):
        cs=[(name,params|{"format":fmt} if name not in ("capabilities","read_text") else params) for name,params in old_calls]
        ta,ra,_=old.session(A,cs,version,strict);tb,rb,_=old.session(B,cs,version,strict)
        assert normalize_tools(ta)==normalize_tools(tb)
        for (name,_),oa,nb in zip(cs,ra,rb):
            if name=="capabilities":oa["content"][0]["text"]=oa["content"][0]["text"].replace("blindsight 0.27.0","blindsight 0.28.0",1)
            assert oa==nb,(name,version,fmt)
            n+=1
# All six real APNG defaults retain exact JSON and text except the now
# obsolete APNG scope sentence. This is a factual docs/text correction.
default=[]
for r in manifest["real"]:
    path=RAW/(r["id"]+".png")
    flags=[path,"-m","stats,colors","-f","json"]
    assert old.call_cli(A,flags)==old.call_cli(B,flags)
    text_flags=[path,"-m","stats,colors","-f","text"]
    before=old.call_cli(A,text_flags);after=old.call_cli(B,text_flags)
    assert before.replace("later APNG indices unsupported","later APNG indices use strict 8-bit selection; partial-alpha overlaps may be refused")==after
    default.append(r["id"])
report={"selected_cases":len(checkrows),"modern_mcp_native_and_strict_calls":len(call)*2,
        "selected_receipts":checkrows,"changed_runtime_members":changed,"added_runtime_members":added,
        "unchanged_runtime_members":len(a)-len(changed),"archived_geometry_exact":geo_count,"archived_image_exact":len(hs),
        "old_tool_reply_pairs_exact_except_version":n,"real_apng_default_json_exact":default,"default_text_only_notice_changed":True}
OUT.write_text(json.dumps(report,indent=2)+"\n")
print({k:v for k,v in report.items() if k!="selected_receipts"},flush=True)
