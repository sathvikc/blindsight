"""Reproduce installed region composition on frozen public inputs, offline.

Run outside the checkout with candidate wheel imported via PYTHONPATH and
separate baseline/candidate console script directories. Source rasters are
hash checked, not downloaded or committed.
"""
from __future__ import annotations

import argparse
import asyncio
from decimal import Decimal, localcontext
from fractions import Fraction
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import timeit

import cv2
import jsonschema
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = json.loads((Path(__file__).parent/"manifest.json").read_text())


def prepare(assets):
    work=assets/"generated";work.mkdir(exist_ok=True)
    raw={}
    for s in MANIFEST["sources"]:
        source=assets/(s["id"]+".jpg")
        assert hashlib.sha256(source.read_bytes()).hexdigest()==s["source_sha256"],s["id"]
        with Image.open(source) as im:
            assert list(im.size)==s["decoded_source_size"]
            raw[s["id"]]=np.asarray(im.convert("RGB"))
        Image.fromarray(raw[s["id"]]).save(work/(s["id"]+".png"))
    rows=[]
    qw,qh=MANIFEST["query_size"]
    for t in MANIFEST["transforms"]:
        ref=raw[t["source"]]
        rad=math.radians(t["angle"]);a=math.cos(rad)*t["scale"];c=math.sin(rad)*t["scale"]
        M=np.array([[a,-c,t["origin"][0]],[c,a,t["origin"][1]]],dtype=np.float64)
        q=cv2.warpAffine(ref,M,(qw,qh),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
        qp=work/(t["id"]+".png");rp=work/(t["source"]+".png")
        Image.fromarray(q).save(qp)
        rows.append({"id":t["id"],"query":str(qp),"reference":str(rp),"truth":M.tolist()})
    first=rows[0];p=Path(first["query"])
    patch=Image.open(p).convert("RGB")
    duplicate=Image.new("RGB",(680,260),"#ddd")
    duplicate.paste(patch,(10,10));duplicate.paste(patch,(350,10))
    duplicate.save(work/"duplicate.png")
    edit=patch.copy();ImageDraw.Draw(edit).rectangle((145,100,175,130),fill="red")
    edit.save(work/"edit.png")
    patch.crop((30,30,210,210)).save(work/"small.png")
    Image.new("RGB",(320,240),"white").save(work/"blank.png")
    animated=work/"animated.gif"
    patch.save(animated,save_all=True,append_images=[edit],duration=50,loop=1)
    ref=Image.open(first["reference"]).convert("RGB")
    exif=Image.Exif();exif[274]=6
    ref.save(work/"oriented.jpg",quality=96,exif=exif)
    # Retain original RGB beneath alpha, change only alpha samples.
    channel=Image.new("L",ref.size,255)
    ImageDraw.Draw(channel).rectangle((275,205,350,265),fill=0)
    alpha=ref.convert("RGBA");alpha.putalpha(channel);alpha.save(work/"alpha.png")
    rows.extend([
        {"id":"unrelated","query":first["query"],"reference":rows[-1]["reference"]},
        {"id":"blank","query":str(work/"blank.png"),"reference":first["reference"]},
        {"id":"duplicate","query":first["query"],"reference":str(work/"duplicate.png")},
        {"id":"animated","query":str(animated),"reference":str(animated)},
        {"id":"oriented","query":first["query"],"reference":str(work/"oriented.jpg"),"truth":first["truth"]},
        {"id":"alpha","query":first["query"],"reference":str(work/"alpha.png"),"truth":first["truth"]},
    ])
    return work,rows


def env_for(target=None,strict=False):
    env=dict(os.environ,OMP_THREAD_LIMIT="1",BLINDSIGHT_MCP_JSON_ONLY="1" if strict else "0")
    env.pop("PYTHONPATH",None)
    if target:env["PYTHONPATH"]=str(target)
    return env


def session(bin_dir, env, calls, version="2025-06-18"):
    frames=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":version,
             "capabilities":{},"clientInfo":{"name":"composition","version":"1"}}},
            {"jsonrpc":"2.0","method":"notifications/initialized"},
            {"jsonrpc":"2.0","id":2,"method":"tools/list"}]
    for i,(name,args) in enumerate(calls,3):
        frames.append({"jsonrpc":"2.0","id":i,"method":"tools/call",
                       "params":{"name":name,"arguments":args}})
    proc=subprocess.run([str(bin_dir/"blindsight-mcp")],input="".join(json.dumps(f)+"\n" for f in frames),
                        text=True,capture_output=True,env=env,check=True,timeout=180)
    lines=proc.stdout.splitlines()
    responses=[json.loads(line)["result"] for line in lines]
    assert responses[0]["protocolVersion"]==version and len(responses)==len(calls)+2
    return responses[1]["tools"],responses[2:],[len(line.encode())+1 for line in lines[2:]]


def calls_old(work,rows):
    example=ROOT/"examples"
    first=rows[0]
    return [
        ("describe_image",{"source":str(work/"record-temperature.png"),"modules":["stats","colors","regions"]}),
        ("describe_image",{"source":str(example/"images"/"receipt.png"),"modules":["ocr","tables"],"ocr_word_extents":True}),
        ("read_text",{"source":str(example/"images"/"receipt.png")}),
        ("inspect_region",{"source":first["reference"],"x0":.2,"y0":.2,"x1":.7,"y1":.7,"modules":["stats","colors"]}),
        ("locate_image",{"query":first["query"],"reference":first["reference"]}),
        ("compare_images",{"query":str(work/"edit.png"),"reference":first["reference"]}),
        ("find_occurrences",{"query":str(work/"small.png"),"reference":first["reference"]}),
        ("measure_viewport_overlap",{"first":str(example/"viewport-overlap"/"first.png"),"second":str(example/"viewport-overlap"/"second.png")}),
        ("measure_color_regions",{"source":str(work/"blank.png"),"color":"#ffffff"}),
        ("capabilities",{}),
    ]


def data(result):
    assert not result["isError"],result
    return json.loads(result["content"][0]["text"])


def oracle(matrix,box,inverse=False):
    # Separate decimal coordinate computation and OpenCV matrix library.
    with localcontext() as ctx:
        ctx.prec=50
        a,b,t,c,d,u=[Decimal(str(v)) for row in matrix for v in row]
        x,y,X,Y=box;points=[(x,y),(X,y),(X,Y),(x,Y)]
        output=[]
        for x,y in points:
            x,y=Decimal(str(x)),Decimal(str(y))
            if inverse:
                det=a*d-b*c
                out=((d*(x-t)-b*(y-u))/det,(-c*(x-t)+a*(y-u))/det)
            else:out=(a*x+b*y+t,c*x+d*y+u)
            output.append(list(map(float,out)))
    m=np.asarray(matrix,np.float64)
    if inverse:m=cv2.invertAffineTransform(m)
    cv=cv2.transform(np.asarray(points,np.float64).reshape(1,4,2),m)[0]
    assert np.max(np.abs(np.asarray(output)-cv))<1e-8
    return np.asarray(output),cv


def check_geometry(loc,result,box,direction="query_to_reference"):
    assert result["status"]=="mapped",result
    decimal,opencv=oracle(loc["query_to_reference"],box,direction=="reference_to_query")
    actual=np.asarray(result["target_quad"])
    error=max(float(np.max(np.abs(actual-decimal))),float(np.max(np.abs(actual-opencv))))
    assert error<1e-8
    w,h=result["target_size"];edges=result["target_box_pixels"]
    expected=[math.floor(min(Fraction(float(p[0])) for p in actual)*w),
              math.floor(min(Fraction(float(p[1])) for p in actual)*h),
              math.ceil(max(Fraction(float(p[0])) for p in actual)*w),
              math.ceil(max(Fraction(float(p[1])) for p in actual)*h)]
    assert edges==expected
    return error


def truth_error(row,loc,result):
    if "truth" not in row:return None
    w,h=loc["query_size"]
    pts=np.asarray([[x*w-.5,y*h-.5] for x,y in
                   [(result["source_bbox"][0],result["source_bbox"][1]),
                    (result["source_bbox"][2],result["source_bbox"][1]),
                    (result["source_bbox"][2],result["source_bbox"][3]),
                    (result["source_bbox"][0],result["source_bbox"][3])]],np.float64)
    truth=cv2.transform(pts.reshape(1,4,2),np.array(row["truth"],np.float64))[0]+.5
    observed=np.asarray(result["target_quad"])*np.asarray(loc["reference_size"])
    return float(np.max(np.linalg.norm(observed-truth,axis=1)))


async def official(bin_dir,env,requests):
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    async with stdio_client(StdioServerParameters(command=str(bin_dir/"blindsight-mcp"),env=env)) as (r,w):
        async with ClientSession(r,w) as client:
            init=await client.initialize()
            assert init.protocolVersion=="2025-06-18"
            tools=(await client.list_tools()).tools
            assert len(tools)==10 and sum(t.outputSchema is not None for t in tools)==8
            for args,expected in requests:
                reply=await client.call_tool("map_region",{k:v for k,v in args.items() if k!="format"})
                assert not reply.isError and reply.structuredContent==expected
            err=await client.call_tool("map_region",{"location":{},"region":[0,0,1,1]})
            assert err.isError and err.structuredContent is None


def main():
    import blindsight
    from blindsight import map_region
    parser=argparse.ArgumentParser()
    parser.add_argument("--assets",type=Path,required=True)
    parser.add_argument("--baseline-bin",type=Path,required=True)
    parser.add_argument("--candidate-bin",type=Path,required=True)
    parser.add_argument("--candidate-target",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    opts=parser.parse_args()
    assert blindsight.__version__=="0.26.0" and str(ROOT) not in blindsight.__file__
    work,rows=prepare(opts.assets.resolve())
    oldenv=env_for();newenv=env_for(opts.candidate_target);strict=env_for(opts.candidate_target,True)
    old_calls=calls_old(work,rows)
    parity=0
    # Existing tools' exact wire objects survive both ordinary and strict modes.
    for version,only in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
        for fmt in (("json",) if only else ("text","json")):
            calls=[(name,args if name in ("read_text","capabilities") else args|{"format":fmt}) for name,args in old_calls]
            before,old,_=session(opts.baseline_bin,env_for(strict=only),calls,version)
            after,new,_=session(opts.candidate_bin,env_for(opts.candidate_target,only),calls,version)
            assert before==[t for t in after if t["name"]!="map_region"]
            for (name,_),a,b in zip(calls,old,new):
                if name=="capabilities":
                    a["content"][0]["text"]=a["content"][0]["text"].replace("blindsight 0.25.0","blindsight 0.26.0",1)
                assert a==b,(version,only,fmt,name)
                parity+=1
    # Actual location results in both installed versions, including negatives.
    loc_calls=[("locate_image",{"query":r["query"],"reference":r["reference"],"format":"json"}) for r in rows]
    _,old,_=session(opts.baseline_bin,oldenv,loc_calls)
    _,new,_=session(opts.candidate_bin,newenv,loc_calls)
    assert old==new
    cases=[];requests=[]
    region=MANIFEST["query_region"]
    for row,response in zip(rows,new):
        loc=data(response)
        assert response["structuredContent"]==loc
        item={"id":row["id"],"location":loc}
        args={"location":loc,"region":region,"format":"json"}
        result=map_region(loc,region);requests.append((args,result))
        item["mapping"]=result
        if row["id"] in ("unrelated","blank","duplicate","animated"):
            assert result["status"]=="abstain",(row["id"],result)
        if result["status"]=="mapped":
            item["oracle_error"]=check_geometry(loc,result,region)
            item["truth_max_native_px"]=truth_error(row,loc,result)
            # Actual native crop with full metadata, then compose a local
            # rectangle from that crop back into the measured reference.
            _,crop_reply,_=session(opts.candidate_bin,newenv,[("inspect_region",{"source":row["reference"],"modules":["stats"],"format":"json",**result["inspect_region"]})])
            target_crop=data(crop_reply[0])
            assert target_crop["region"]["box_pixels"]==result["target_box_pixels"]
            if row["id"]=="alpha":assert target_crop["image_view"]["alpha_zero_pixels"]>0
            _,qreply,_=session(opts.candidate_bin,newenv,[("inspect_region",{"source":row["query"],"modules":["stats"],
                  "format":"json","x0":.125,"y0":.125,"x1":.875,"y1":.875})])
            qcrop=data(qreply[0])
            local=[.2,.25,.7,.75]
            composed=map_region(loc,local,crop=qcrop)
            assert composed["status"]=="mapped"
            x,y,X,Y=qcrop["region"]["box_pixels"];w,h=loc["query_size"]
            full=[(x+local[0]*(X-x))/w,(y+local[1]*(Y-y))/h,(x+local[2]*(X-x))/w,(y+local[3]*(Y-y))/h]
            assert composed==map_region(loc,full)
            item["crop_composition"]=composed;requests.append(({"location":loc,"region":local,"crop":qcrop,"format":"json"},composed))
            # Inverse rectangle centered inside the mapped region, deliberately
            # not the bounding rectangle of a rotated polygon.
            cx,cy=np.asarray(result["target_quad"]).mean(axis=0);rw,rh=loc["reference_size"]
            inv_box=[float(cx-6/rw),float(cy-6/rh),float(cx+6/rw),float(cy+6/rh)]
            inv=map_region(loc,inv_box,direction="reference_to_query")
            assert inv["status"]=="mapped"
            check_geometry(loc,inv,inv_box,"reference_to_query")
            requests.append(({"location":loc,"region":inv_box,"direction":"reference_to_query","format":"json"},inv))
            item["inverse"]=inv
            fixed=map_region(loc,MANIFEST["inverse_region"],direction="reference_to_query")
            if fixed["status"]=="mapped":check_geometry(loc,fixed,MANIFEST["inverse_region"],"reference_to_query")
            requests.append(({"location":loc,"region":MANIFEST["inverse_region"],"direction":"reference_to_query","format":"json"},fixed))
            item["fixed_inverse"]=fixed
            outside=map_region(loc,[0,0,.02,.02],direction="reference_to_query")
            assert outside["status"]=="abstain"
            requests.append(({"location":loc,"region":[0,0,.02,.02],"direction":"reference_to_query","format":"json"},outside))
            if row["id"]=="oriented":
                _,display,_=session(opts.candidate_bin,newenv,[("inspect_region",{"source":row["reference"],"modules":["stats"],
                  "format":"json","coordinate_frame":"display","x0":.2,"y0":.2,"x1":.8,"y1":.8})])
                try:map_region(loc,[.2,.2,.8,.8],direction="reference_to_query",crop=data(display[0]))
                except ValueError: item["display_crop_rejected"]=True
                else:raise AssertionError("display crop accepted")
        cases.append(item)
    # Comparison's measured region is directly composable, not a new detector.
    _,replies,_=session(opts.candidate_bin,newenv,[("compare_images",{"query":str(work/"edit.png"),"reference":rows[0]["reference"],"format":"json"})])
    comp=data(replies[0])
    if comp["status"]=="compared" and comp["regions"]:
        box=comp["regions"][0]["query_bbox"];mapped=map_region(comp,box)
        assert mapped["status"]=="mapped"
        assert np.max(np.abs(np.asarray(mapped["target_quad"])-np.asarray(comp["regions"][0]["reference_quad"])))<1e-8
        requests.append(({"location":comp,"region":box,"format":"json"},mapped))
        cases.append({"id":"comparison-region","comparison":comp,"mapping":mapped})
    # Actual installed CLI and MCP for every composed result.
    for i,(args,expected) in enumerate(requests):
        locfile=work/"saved-location.json";locfile.write_text(json.dumps(args["location"]))
        cli=[str(opts.candidate_bin/"blindsight"),str(locfile),"--map-region",*map(str,args["region"]),"-f","json"]
        if "direction" in args:cli+=["--map-direction",args["direction"]]
        if "crop" in args:
            cropfile=work/"saved-crop.json";cropfile.write_text(json.dumps(args["crop"]));cli+=["--map-crop",str(cropfile)]
        assert json.loads(subprocess.check_output(cli,env=newenv,text=True))==expected,i
    wire={}
    for version,only in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
        tools,replies,sizes=session(opts.candidate_bin,env_for(opts.candidate_target,only),
            [("map_region",args if not only else {k:v for k,v in args.items() if k!="format"}) for args,_ in requests],version)
        schema=next(t.get("outputSchema") for t in tools if t["name"]=="map_region")
        for (_,expected),reply in zip(requests,replies):
            assert data(reply)==expected
            assert reply.get("structuredContent")== (expected if version=="2025-06-18" else None)
            if only:jsonschema.validate(expected,schema)
        wire[version+("-strict" if only else "")]={"total":sum(sizes),"max":max(sizes)}
    asyncio.run(official(opts.candidate_bin,strict,requests))
    positive=next(c for c in cases if c.get("mapping",{}).get("status")=="mapped")
    loc=positive["location"];mat=loc["query_to_reference"];box=region
    def manual():
        x,y,X,Y=box
        points=[[a*p+b*q+c for a,b,c in mat] for p,q in ((x,y),(X,y),(X,Y),(x,Y))]
        w,h=loc["reference_size"]
        return [math.floor(min(p[0] for p in points)*w),math.floor(min(p[1] for p in points)*h),
                math.ceil(max(p[0] for p in points)*w),math.ceil(max(p[1] for p in points)*h)]
    timing={key:statistics.median(timeit.repeat(fn,repeat=7,number=3000))/3000*1e6
            for key,fn in (("manual_us",manual),("guarded_us",lambda:map_region(loc,box)))}
    summary={"old_result_parity":parity,"old_actual_location_parity":len(rows),
             "composed_installed_cases":len(requests),"official_validated":len(requests),
             "mapping_wire_bytes":wire,"pure_mapping_timing":timing,
             "sources":{r["id"]:{"location":r.get("location",{}).get("status"),
              "mapped":r["mapping"]["status"],"reason":r["mapping"].get("reason"),
              "oracle_error":r.get("oracle_error"),"truth_max_native_px":r.get("truth_max_native_px")}
              for r in cases},
             "generated_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in work.glob("*") if p.suffix!=".json"}}
    opts.out.mkdir(exist_ok=True)
    (opts.out/"verification.json").write_text(json.dumps(summary,indent=2)+"\n")
    (opts.out/"frozen-results.json.gz").write_bytes(gzip.compress(json.dumps(cases,indent=2).encode(),mtime=0))
    print(json.dumps(summary,indent=2))


if __name__=="__main__":main()
