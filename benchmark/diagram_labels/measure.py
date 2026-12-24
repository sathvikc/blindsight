"""Measure the frozen association contract, not general diagram understanding."""
import json
import sys
from pathlib import Path
from collections import Counter

from blindsight import extract
from association import associate

HERE = Path(__file__).resolve().parent

def area(b):
    return max(0,b[2]-b[0])*max(0,b[3]-b[1])

def intersection(a,b):
    return area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])

def iou(a,b):
    i=intersection(a,b)
    return i/(area(a)+area(b)-i) if i else 0

def nearest(box, nodes):
    if not nodes: return None
    return min(range(len(nodes)),key=lambda j: sum(
        ((box[k]+box[k+2])-(nodes[j][k]+nodes[j][k+2]))**2 for k in (0,1)))

def verdict(r):
    return r["candidates"][0] if r["status"]=="inside" else None

def compare(counter, expected, picked, prefix):
    if picked is None:
        counter[prefix+"_abstain"]+=1
        if expected is None: counter[prefix+"_negative_ok"]+=1
    elif picked==expected:
        counter[prefix+"_positive_ok"]+=1
    else:
        counter[prefix+"_false"]+=1

def score(root):
    freeze=json.loads((HERE/"freeze.json").read_text())
    groups={}
    for name,truth in freeze.items():
        group=groups.setdefault(truth["group"],Counter())
        c=Counter()
        boxes=truth["boxes"]
        data=[dict(zip(("x0","y0","x1","y1"),r["box"]),text=r["text"]) for r in truth["labels"]]
        graph={"nodes":[dict(id=i,box=b) for i,b in enumerate(boxes)]}
        c["oracle_positive"]=sum(t["node"] is not None for t in truth["labels"])
        c["oracle_negative"]=len(data)-c["oracle_positive"]
        for r,t in zip(associate(graph,data),truth["labels"]):
            compare(c,t["node"],verdict(r),"oracle")
            compare(c,t["node"],nearest(r["box"],boxes),"oracle_nearest")
        d=extract(str(root/(name+".png")),modules=["ocr","diagram"])
        if not d.get("ocr").available:
            raise RuntimeError(d.get("ocr").note)
        actual=d.get("diagram").data
        det=[n["box"] for n in actual["nodes"]]
        mapping={}
        for i,b in enumerate(det):
            matches=[(iou(b,t),j) for j,t in enumerate(boxes)]
            if matches and max(matches)[0]>=.6: mapping[i]=max(matches)[1]
        c["annotated_nodes"]=len(boxes)
        c["detected_nodes"]=len(det)
        c["matched_nodes"]=len(set(mapping.values()))
        inverse={v:k for k,v in mapping.items()}
        for r,t in zip(associate(actual,data),truth["labels"]):
            expected=t["node"]
            node=verdict(r)
            compare(c,expected,mapping.get(node,-1) if node is not None else None,"detector_oracle")
        lines=associate(actual,d.get("ocr").data["line_boxes"])
        c["actual_ocr_lines"]=len(lines)
        exact={}
        for r in lines:
            candidates=[(intersection(r["box"],t["box"])/min(area(r["box"]),area(t["box"])),j)
                        for j,t in enumerate(truth["labels"]) if intersection(r["box"],t["box"])]
            matches=[(v,j) for v,j in candidates if v>=.55 and r["text"]==truth["labels"][j]["text"]]
            if not matches:
                c["unrated_ocr_lines"]+=1
                if verdict(r) is not None: c["unrated_definite_lines"]+=1
                continue
            _, j=max(matches)
            t=truth["labels"][j]
            exact[j]=r
            node=verdict(r)
            compare(c,t["node"],mapping.get(node,-1) if node is not None else None,"actual_exact")
            n=nearest(r["box"],det)
            compare(c,t["node"],mapping.get(n,-1) if n is not None else None,"actual_nearest")
        c["exact_text_matches"]=len(exact)
        c["annotated_lines"]=len(truth["labels"])
        for a,b in truth["paths"]:
            c["expected_paths"]+=1
            if a not in inverse or b not in inverse: continue
            route=d.diagram_path(inverse[a],inverse[b])
            if route is None: continue
            ids=[inverse[a]]
            for index in route:
                u,v=actual["links"][index]["ends"]
                ids.append(v if u==ids[-1] else u)
            path={"nodes":[{"id": i,"lines":[r for r in lines if verdict(r)==i]} for i in ids]}
            c["observed_paths"]+=1
            if any(n["lines"] for n in path["nodes"]): c["paths_with_some_lines"]+=1
            if all(n["lines"] for n in path["nodes"]): c["paths_with_all_lines"]+=1
        group.update(c)
        print(name,dict(c))
    print("totals",json.dumps({k:dict(v) for k,v in groups.items()},indent=2,sort_keys=True))

if __name__=="__main__":
    score(Path(sys.argv[1]))
