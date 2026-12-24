"""Score actual baseline or candidate extract() against frozen scope queries."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import time
from PIL import Image
from blindsight import extract, ImageDescriptor, ModuleResult

HERE=Path(__file__).resolve().parent


def iou(a,b):
    x0,y0=max(a[0],b[0]),max(a[1],b[1])
    x1,y1=min(a[2],b[2]),min(a[3],b[3])
    intersection=max(0,x1-x0)*max(0,y1-y0)
    return intersection / ((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection)


def match(box,records):
    matches=sorted(((iou(box,r["box"]),r["id"]) for r in records),reverse=True)
    if not matches or matches[0][0]<0.8 or (len(matches)>1 and matches[0][0]==matches[1][0]):
        return None
    return matches[0][1]


def inside(box,crop):
    return crop[0]<box[0] and crop[1]<box[1] and box[2]<crop[2] and box[3]<crop[3]


def actual_route(graph, start, links):
    route=[start]
    for i in links:
        a,b=graph["links"][i]["ends"]
        if route[-1] not in (a,b):
            raise AssertionError("broken witness")
        route.append(b if a==route[-1] else a)
    return route


def score(d,case,mode):
    if mode=="baseline":
        containment=d.get("containment").data
        graph=d.get("diagram").data
        scopes=[]
    else:
        data=d.get("scoped_diagram").data
        containment=data["containment"]
        scopes=data["scopes"]
    frames=containment["frames"]
    matches=[match(box,frames) for box in case["frames"]]
    fid=matches[-1] if matches else None
    seen=[]
    if fid is not None:
        current=fid
        while current is not None:
            seen.append(current)
            current=frames[current]["parent"]
    chain_ok=bool(matches) and None not in matches and seen[::-1]==matches
    scope=None
    eligible_nodes=None
    if chain_ok:
        if mode=="baseline":
            crop=frames[fid]["inner"]
            nodes_inside={n["id"] for n in graph["nodes"] if inside(n["box"],crop)}
            links=[e for e in graph["links"] if all(i in nodes_inside for i in e["ends"])
                   and all(crop[0]<x<crop[2] and crop[1]<y<crop[3] for x,y in e["path"])]
            graph={**graph,"links":links}
            scope=graph
            eligible_nodes=[n for n in graph["nodes"] if n["id"] in nodes_inside]
        else:
            scope=next((s["graph"] for s in scopes if s["frame"]==fid),None)
            if scope is not None:
                eligible_nodes=scope["nodes"]
    out={"frame_chain":chain_ok,"scope":scope is not None,"queries":[],
         "scopes_with_links":[s["frame"] for s in scopes if s["graph"]["links"]]}
    if not case["scope_expected"]:
        # An unsupported target must not be promoted to a measured scope.
        out["control_false_scope"]=scope is not None and bool(scope["links"])             if scope is not None else False
        return out
    for q in case["queries"]:
        label="positive" if q["route"] is not None else "negative"
        status="abstain"
        actual=None
        if scope is not None:
            node_matches=[match(b,eligible_nodes) for b in case["nodes"]]
            a,b=node_matches[q["start"]],node_matches[q["end"]]
            if a is not None and b is not None:
                if mode=="baseline":
                    filtered=ImageDescriptor(d.source,d.width,d.height,
                        [ModuleResult("diagram","diagram",True,scope)])
                    links=filtered.diagram_path(a,b,directed=q["directed"])
                else:
                    answer=d.scoped_diagram_path(fid,a,b,directed=q["directed"])
                    if answer is not None:
                        assert answer["frames"]==matches
                    links=answer["links"] if answer is not None else None
                if links is not None:
                    route=actual_route(scope,a,links)
                    actual=[node_matches.index(i) if i in node_matches else -1 for i in route]
                status=("correct" if actual==q["route"] else
                        "miss" if actual is None else "false")
        out["queries"].append({"label":label,"status":status,"actual":actual,"expected":q["route"]})
    return out


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["baseline","candidate"])
    parser.add_argument("synthetic",type=Path)
    parser.add_argument("public",type=Path)
    args=parser.parse_args()
    results={}
    modules=["diagram","containment"] if args.mode=="baseline" else ["scoped_diagram"]
    for group,root in [("synthetic",args.synthetic),("public",args.public)]:
        cases=json.loads((HERE/(group+".json")).read_text())
        for name,case in cases.items():
            image=root/(Path(name).with_suffix(".png").name if group=="public" else name+".png")
            assert hashlib.sha256(Image.open(image).convert("RGB").tobytes()).hexdigest()==case["rgb_sha256"]
            durations=[]
            for _ in range(3):
                t=time.perf_counter()
                d=extract(str(image),modules=modules)
                durations.append((time.perf_counter()-t)*1000)
            result=score(d,case,args.mode)
            result.update(group=group,split=case["split"],median_ms=round(statistics.median(durations),2),
                          module_json_bytes=len(json.dumps(d.to_json()["modules"],separators=(",",":")).encode()))
            results[name]=result
    print(json.dumps(results,indent=2))


if __name__=="__main__":
    main()
