"""Run installed package parity, independent clipping and frozen ROI scoring."""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import timeit

import cv2
import jsonschema
import numpy as np
from PIL import Image
import blindsight

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
MANIFEST=json.loads((HERE/"manifest.json").read_text())
PROTOCOLS=("2024-11-05","2025-03-26","2025-06-18")
cv2.setNumThreads(1)

def env(target,strict=False):
    return dict(os.environ,PYTHONPATH=str(target),OMP_THREAD_LIMIT="1",
                BLINDSIGHT_MCP_JSON_ONLY="1" if strict else "0")

def call_cli(target,flags):
    return subprocess.check_output([str(target/"bin/blindsight"),*map(str,flags)],env=env(target),text=True)

def session(target,calls,version="2025-06-18",strict=False):
    frames=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":version,"capabilities":{},"clientInfo":{"name":"retention","version":"1"}}},
            {"jsonrpc":"2.0","method":"notifications/initialized"},
            {"jsonrpc":"2.0","id":2,"method":"tools/list"}]
    for i,(name,args) in enumerate(calls,3):
        frames.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":name,"arguments":args}})
    proc=subprocess.run([str(target/"bin/blindsight-mcp")],input="".join(json.dumps(f)+"\n" for f in frames),text=True,capture_output=True,env=env(target,strict),check=True,timeout=180)
    lines=proc.stdout.splitlines()
    replies=[json.loads(l)["result"] for l in lines]
    assert replies[0]["protocolVersion"]==version and len(replies)==len(calls)+2,proc.stderr
    return replies[1]["tools"],replies[2:],[len(l.encode())+1 for l in lines[2:]]

def payload(reply):
    assert not reply["isError"],reply
    return json.loads(reply["content"][0]["text"])

def cv_clip(matrix,box,guard):
    """Strong same-transform manual baseline: inverse and float32 intersection."""
    l,t,r,b=box
    pts=np.array([[[l,t],[r,t],[r,b],[l,b]]],np.float64)
    inv=cv2.transform(pts,cv2.invertAffineTransform(np.array(matrix,np.float64)))[0].astype(np.float32)
    total=abs(cv2.contourArea(inv))
    if total <= 0: return None
    a,c=np.array(matrix)[:,0]
    b,d=np.array(matrix)[:,1]
    det=a*d-b*c
    gx=guard*math.hypot(b,d)/det;gy=guard*math.hypot(a,c)/det
    def area(x,y,X,Y):
        if x>=X or y>=Y:return 0.
        value,_=cv2.intersectConvexConvex(inv,np.array([[x,y],[X,y],[X,Y],[x,Y]],np.float32))
        return max(0.,min(1.,value/total))
    f=area(0,0,1,1);lo=area(gx,gy,1-gx,1-gy);hi=area(-gx,-gy,1+gx,1+gy)
    # Numerical tolerance, not a model threshold, for float32 intersection.
    eps=1e-6
    status="outside" if hi <= eps else "fully_retained" if lo >= 1-eps else "partial" if lo > eps and hi < 1-eps else "indeterminate"
    return {"status":status,"fraction":f,"guarded_interval":[lo,hi]}

def duplicate_witness(q,r):
    """Supplement independent SIFT baseline with exact RGB duplicate verification."""
    with Image.open(q) as im: query=np.asarray(im.convert("RGB"))
    with Image.open(r) as im: ref=np.asarray(im.convert("RGB"))
    h,w=query.shape[:2]
    if h>ref.shape[0] or w>ref.shape[1]: return False
    scores=cv2.matchTemplate(ref,query,cv2.TM_SQDIFF_NORMED)
    points=np.argwhere(scores<=1e-6)
    # Bounded verification; a second exact native translation, not proof of uniqueness.
    if len(points)>1000:return False
    count=0
    for y,x in points:
        if np.array_equal(ref[y:y+h,x:x+w],query):
            count+=1
            if count>=2:return True
    return False

def old_archive_requests():
    archived=json.load(gzip.open(ROOT/"benchmark/region-composition/frozen-results.json.gz","rt"))
    original=json.loads((ROOT/"benchmark/region-composition/manifest.json").read_text())
    requests=[]
    for row in archived:
        loc=row.get("location",row.get("comparison"))
        requests.append(({"location":loc,"region":row["mapping"].get("source_bbox",original["query_region"]),"format":"json"},row["mapping"]))
        if "crop_composition" not in row:continue
        qsize=loc["query_size"];w,h=qsize
        pixels=[math.floor(.125*w),math.floor(.125*h),math.ceil(.875*w),math.ceil(.875*h)]
        crop={"original_width":w,"original_height":h,"coordinate_frame":"crop-local-encoded","exif_applied":False,"box_pixels":pixels}
        requests.append(({"location":loc,"region":[.2,.25,.7,.75],"crop":crop,"format":"json"},row["crop_composition"]))
        requests.append(({"location":loc,"region":row["inverse"]["source_bbox"],"direction":"reference_to_query","format":"json"},row["inverse"]))
        requests.append(({"location":loc,"region":original["inverse_region"],"direction":"reference_to_query","format":"json"},row["fixed_inverse"]))
        requests.append(({"location":loc,"region":[0,0,.02,.02],"direction":"reference_to_query","format":"json"},{"status":"abstain","direction":"reference_to_query","reason":"target_region_outside_image"}))
    assert len(requests)==35
    return requests

async def sdk(target,cases):
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    async with stdio_client(StdioServerParameters(command=str(target/"bin/blindsight-mcp"),env=env(target,True))) as (r,w):
        async with ClientSession(r,w) as client:
            await client.initialize()
            listing=await client.list_tools()
            assert any(t.name=="measure_region_retention" and t.outputSchema for t in listing.tools)
            for args,expected in cases:
                response=await client.call_tool("measure_region_retention",{k:v for k,v in args.items() if k!="format"})
                assert not response.isError and response.structuredContent==expected
            malformed=await client.call_tool("measure_region_retention",{"location":cases[0][0]["location"],"region":[2,0,3,1]})
            assert malformed.isError and malformed.structuredContent is None

def main():
    p=argparse.ArgumentParser()
    for k in ("assets","registrations","baseline","candidate","out"):
        p.add_argument("--"+k,type=Path,required=True)
    args=p.parse_args()
    A,B=args.baseline.resolve(),args.candidate.resolve()
    assert blindsight.__version__=="0.27.0" and str(B) in blindsight.__file__
    records=json.loads(args.registrations.read_text())
    assets=args.assets.resolve()
    for pair in MANIFEST["pairs"]:
        for key in ("query","reference"):
            assert hashlib.sha256((assets/pair[key]).read_bytes()).hexdigest()==pair[key+"_hash"]
    locations=[]
    calls=[("compare_images" if pair["operation"]=="compare" else "locate_image",
            {"query":str(assets/pair["query"]),"reference":str(assets/pair["reference"]),"format":"json"}) for pair in MANIFEST["pairs"]]
    _,old,_=session(A,calls);_,new,_=session(B,calls)
    assert old==new
    for reply,record in zip(new,records):
        loc=payload(reply)
        assert loc==record["existing_location"],record["id"]
        locations.append(loc)
    cases=[]; measured=[]; summary=Counter();fraction_errors=[]
    duplicate_checks={}
    with tempfile.TemporaryDirectory() as temp:
        save=Path(temp)/"location.json"
        for pair,rec,loc in zip(MANIFEST["pairs"],records,locations):
            assert pair["id"]==rec["id"]
            match=loc.get("location",loc)
            qpath,rpath=assets/pair["query"],assets/pair["reference"]
            duplicate=duplicate_witness(qpath,rpath)
            duplicate_checks[pair["id"]]=duplicate
            independent=rec["opencv_baseline"]
            for row in pair["regions"]:
                rw,rh=pair["reference_size"]
                box=[v/d for v,d in zip(row["reference_box_pixels"],[rw,rh,rw,rh])]
                out=blindsight.measure_region_retention(loc,box)
                expected=row["truth"]
                region_args={"location":loc,"region":box,"format":"json"}
                save.write_text(json.dumps(loc))
                assert json.loads(call_cli(B,[save,"--measure-retention",*box,"-f","json"]))==out
                cases.append((region_args,out))
                old_mapper=blindsight.map_region(loc,box,direction="reference_to_query")["status"]
                strongest=None
                if independent:
                    adjusted=np.asarray(independent["edge_matrix"],np.float64).copy()
                    adjusted[:,:2]*=np.asarray(pair["query_size"])
                    strongest=cv_clip(adjusted,row["reference_box_pixels"],max(1.,independent["max_residual_native_px"]))
                independent_status=(strongest or {}).get("status","indeterminate")
                duplicate_aware_status="indeterminate" if duplicate else independent_status
                same_fit=None
                if "estimated_visible_fraction" in out:
                    rw,rh=match["reference_working_size"]
                    m=np.array(match["query_to_reference"],np.float64)*np.array([rw,rh])[:,None]
                    same_fit=cv_clip(m,[v*d for v,d in zip(box,[rw,rh,rw,rh])],out["guard_reference_working_px"])
                    assert same_fit and same_fit["status"]==out["status"],(pair["id"],row,out,same_fit)
                    assert abs(same_fit["fraction"]-out["estimated_visible_fraction"])<1e-6
                    if row["fraction"] is not None:
                        fraction_errors.append(abs(row["fraction"]-out["estimated_visible_fraction"]))
                summary["candidate_correct"]+=out["status"]==expected
                summary["correct_supported_geometry"]+=out["status"]==expected and expected!="indeterminate"
                summary["geometry_cases"]+=expected!="indeterminate"
                summary["indeterminate_geometry"]+=out["status"]=="indeterminate" and expected!="indeterminate"
                summary["negative_indeterminate"]+=out["status"]==expected=="indeterminate"
                summary["map_region_mapped"]+=old_mapper=="mapped"
                summary["new_classified_old_abstained"]+=out["status"] in ("partial","outside") and old_mapper=="abstain"
                summary["independent_opencv_correct"]+=independent_status==expected
                summary["duplicate_aware_opencv_correct"]+=duplicate_aware_status==expected
                summary["independent_false_classified_negative"]+=expected=="indeterminate" and independent_status!="indeterminate"
                summary["duplicate_aware_false_classified_negative"]+=expected=="indeterminate" and duplicate_aware_status!="indeterminate"
                summary["candidate_false_classified_negative"]+=expected=="indeterminate" and out["status"]!="indeterminate"
                summary["candidate_wrong_nonabstain_geometry"]+=expected!="indeterminate" and out["status"] not in (expected,"indeterminate")
                measured.append({"pair":pair["id"],"region":row["id"],"truth":expected,"truth_fraction":row["fraction"],
                     "result":out,"existing_reverse_mapper":old_mapper,"same_fit_opencv_clip":same_fit,
                     "independent_opencv_clip":strongest,"independent_duplicate_aware_status":duplicate_aware_status})
        wire={}
        for version,strict in [(v,False) for v in PROTOCOLS]+[(PROTOCOLS[-1],True)]:
            tools,replies,sizes=session(B,[("measure_region_retention",a if not strict else {k:v for k,v in a.items() if k!="format"}) for a,_ in cases],version,strict)
            oldtools,_,_=session(A,[],version,strict)
            assert oldtools==[t for t in tools if t["name"]!="measure_region_retention"]
            schema=next(t.get("outputSchema") for t in tools if t["name"]=="measure_region_retention")
            for (_,expected),reply in zip(cases,replies):
                assert payload(reply)==expected
                assert reply.get("structuredContent")== (expected if version==PROTOCOLS[-1] else None)
                if strict:jsonschema.validate(expected,schema)
            wire[version+("-strict" if strict else "")]={"total":sum(sizes),"max":max(sizes)}
        # Verify ordinary text exact across installed platforms and strict rejection.
        textargs={k:v for k,v in cases[0][0].items() if k!="format"}
        save.write_text(json.dumps(textargs["location"]))
        text=call_cli(B,[save,"--measure-retention",*textargs["region"]])
        for version in PROTOCOLS:
            _,reply,_=session(B,[("measure_region_retention",textargs)],version)
            assert not reply[0]["isError"] and reply[0]["content"][0]["text"]+"\n"==text
            assert "structuredContent" not in reply[0]
        _,reply,_=session(B,[("measure_region_retention",textargs|{"format":"text"})],strict=True)
        assert reply[0]["isError"] and "structuredContent" not in reply[0]
        asyncio.run(sdk(B,cases))

    # Replay all previously archived 35 mapping requests, with original crop
    # metadata reconstructed from its literal fixed native crop edges.
    archive=old_archive_requests()
    mapping_calls=[("map_region",req) for req,_ in archive]
    _,old,_=session(A,mapping_calls);_,new,_=session(B,mapping_calls)
    assert old==new
    for (req,expected),reply in zip(archive,new):
        assert payload(reply)==expected,(req,expected)
        assert blindsight.map_region(req["location"],req["region"],direction=req.get("direction","query_to_reference"),crop=req.get("crop"))==expected

    # Existing historical descriptor replies, archived 0.25.0 results, and
    # unchanged wire output across all existing tools and seven modes.
    ex=ROOT/"examples";img=ex/"images";view=ex/"viewport-overlap"
    historical=[
        ("receipt","describe_image",{"source":str(img/"receipt.png"),"modules":["ocr","tables"],"ocr_order":"engine"}),
        ("qr","describe_image",{"source":str(img/"qr_code.png"),"modules":["codes"]}),
        ("diagram","describe_image",{"source":str(ex/"scoped-diagram/whole.png"),"modules":["diagram","containment","scoped_diagram"]}),
        ("animation","describe_image",{"source":str(ex/"animation-frames/status.gif"),"modules":["stats","colors"],"frame_index":2}),
        ("oriented","describe_image",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display"}),
        ("crop-display","inspect_region",{"source":str(ex/"display-coordinates/order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display","x0":.1,"y0":.1,"x1":.9,"y1":.75}),
        ("viewport-positive","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
        ("viewport-identical","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"first.png")}),
    ]
    historical_evidence=json.load(gzip.open(ROOT/"benchmark/mcp-structured-evidence/frozen-results.json.gz","rt"))
    hs=[(tool,params|{"format":"json"}) for _,tool,params in historical]
    _,old,_=session(A,hs);_,new,_=session(B,hs)
    assert old==new
    for (name,_,params),reply in zip(historical,new):
        current=payload(reply)
        if "source" in params:
            source=params["source"];current["source"]=current["source"].replace(source,Path(source).name,1)
        assert current==historical_evidence[name]["data"],name
    old_calls=[
        ("describe_image",{"source":str(img/"receipt.png"),"modules":["stats","ocr"]}),
        ("read_text",{"source":str(img/"receipt.png")}),
        ("inspect_region",{"source":str(img/"receipt.png"),"x0":.1,"y0":.1,"x1":.9,"y1":.9,"modules":["stats"]}),
        ("locate_image",calls[0][1] | {}),
        ("compare_images",calls[2][1] | {}),
        ("find_occurrences",{"query":str(assets/"q01.png"),"reference":str(assets/"r04.png")}),
        ("measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")}),
        ("measure_color_regions",{"source":str(img/"receipt.png"),"color":"#ffffff"}),
        ("map_region",{k:v for k,v in archive[0][0].items() if k!="format"}),
        ("capabilities",{}),
    ]
    parity=0
    for version,strict in [(v,False) for v in PROTOCOLS]+[(PROTOCOLS[-1],True)]:
        for fmt in ("json",) if strict else ("text","json"):
            call=[(name,({**params,"format":fmt} if name not in ("capabilities","read_text") else params)) for name,params in old_calls]
            oldtools,old,_=session(A,call,version,strict);newtools,new,_=session(B,call,version,strict)
            assert oldtools==[t for t in newtools if t["name"]!="measure_region_retention"]
            for (name,_),a,b in zip(call,old,new):
                if name=="capabilities":
                    a["content"][0]["text"]=a["content"][0]["text"].replace("blindsight 0.26.0","blindsight 0.27.0",1)
                assert a==b,(name,version,strict,fmt)
                parity+=1
    # Actual known edit, not a guessed region agreement from comparison JSON.
    with Image.open(assets/"q01.png") as im: control=np.asarray(im.convert("RGB"))
    with Image.open(assets/"q04.png") as im: edited=np.asarray(im.convert("RGB"))
    changed_pixels=int(np.count_nonzero(np.any(control!=edited,axis=2)))
    assert changed_pixels>0
    loc=locations[0];box=cases[1][0]["region"];rw,rh=loc["reference_working_size"]
    m=np.array(loc["query_to_reference"],np.float64)*np.array([rw,rh])[:,None]
    working_box=[v*d for v,d in zip(box,[rw,rh,rw,rh])]
    guard=cases[1][1]["guard_reference_working_px"]
    timing={name:statistics.median(timeit.repeat(fn,number=1000,repeat=5))/1000*1e6
            for name,fn in (("guarded_rational_us",lambda:blindsight.measure_region_retention(loc,box)),
                            ("manual_opencv_clip_us",lambda:cv_clip(m,working_box,guard)))}
    report={"counts":dict(summary),"pairs":len(locations),"regions":len(cases),"max_estimated_fraction_error_against_literal_truth":max(fraction_errors),
            "independent_duplicate_witness":duplicate_checks,"known_edit_changed_query_pixels":changed_pixels,
            "installed":{"all_case_cli_and_4_mcp_modes":len(cases),"official_sdk_strict":len(cases),"new_result_wire_bytes":wire,
                         "text_bytes":len(text.encode())-1,"frozen_mapping_replay":len(archive),"old_historical_payloads":len(historical),
                         "old_result_parity":parity,"actual_alignment_parity":len(locations)},
            "timing":timing,"registration_times":{"existing_median_seconds":statistics.median(r["existing_seconds"] for r in records),
                         "independent_median_seconds":statistics.median(r["opencv_seconds"] for r in records)},"cases":measured}
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="cases"},indent=2))

if __name__=="__main__":main()
