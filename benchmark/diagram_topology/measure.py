"""Measure the actual public extractor, including graph path queries."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import cv2
from PIL import Image

import blindsight

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"diagrams"))
from score import match, score


def truth_reachable(links, start, end, directed):
    edges = {}
    for a, op, b in links:
        a,b=int(a),int(b)
        if not directed or op in ">=":
            edges.setdefault(a,set()).add(b)
        if not directed or op == "=":
            edges.setdefault(b,set()).add(a)
    pending=[start]; seen=set()
    while pending:
        current=pending.pop()
        if current==end:
            return True
        if current not in seen:
            seen.add(current); pending.extend(edges.get(current,()))
    return False


def measure(root, cases, split):
    cv2.setNumThreads(1)
    rows={}
    for name,case in cases.items():
        if split!="all" and case["split"]!=split:
            continue
        path=root/(name+".png")
        with Image.open(path) as im:
            assert list(im.size)==case["size"]
            assert hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()==case["rgb"]
        d=blindsight.extract(str(path),modules=["diagram"])
        result=d.get("diagram")
        assert result.available
        data=result.data
        default=blindsight.extract(str(path)).to_json()
        default.pop("version",None)
        # Default run is intentionally independent of the diagram module.
        default_digest=hashlib.sha256(json.dumps(default,sort_keys=True).encode()).hexdigest()
        if case["group"]=="ambiguity":
            rows[name]=dict(data=data,default=default_digest,ambiguity="excluded: same pixels, conflicting node/link truth")
            continue
        totals=score(case,data["nodes"],data["links"])
        lookup={v:k for k,v in match(data["nodes"],case).items()}
        queries={}
        for directed in (False,True):
            for a in range(len(case["boxes"])):
                for b in range(len(case["boxes"])):
                    if a==b: continue
                    expected=truth_reachable(case["links"],a,b,directed)
                    path_result=d.diagram_path(lookup[a],lookup[b],directed=directed) if a in lookup and b in lookup else None
                    fact="tp" if expected and path_result is not None else "fn" if expected else "fp" if path_result is not None else "tn"
                    totals["query_"+("directed" if directed else "undirected")+"_"+fact]+=1
                    queries[f"{'d' if directed else 'u'}:{a}:{b}"]=path_result
        rows[name]=dict(data=data,default=default_digest,score=dict(totals),queries=queries)
    return dict(version=blindsight.__version__,rows=rows)


if __name__=="__main__":
    root,split=sys.argv[1:3]
    cases=Path(sys.argv[3]) if len(sys.argv)>3 else HERE/"cases.json"
    print(json.dumps(measure(Path(root),json.loads(cases.read_text()),split),indent=2))
