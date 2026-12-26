"""Score one complete five-packet model/effort run without inventing missing answers."""
from __future__ import annotations
import argparse,json
from collections import Counter,defaultdict
from pathlib import Path
from math import comb
HERE=Path(__file__).resolve().parent
ARMS=("none","json","ascii","palette","named_grid")
CONF=("low","medium","high")
def unique(pairs):
    x={}
    for k,v in pairs:
        if k in x:raise ValueError("duplicate JSON key: "+k)
        x[k]=v
    return x
def read(path):return json.loads(path.read_text(),object_pairs_hook=unique)
def counts(rows):
    return {"correct":sum(x["correct"] for x in rows),"n":len(rows),
            "confidence":{c:{"correct":sum(x["correct"] for x in rows if x["confidence"]==c),
                             "n":sum(x["confidence"]==c for x in rows)} for c in CONF}}
def paired(a,b):
    assert a.keys()==b.keys()
    wins=sum(a[c] and not b[c] for c in a);losses=sum(b[c] and not a[c] for c in a)
    d=wins+losses
    return {"wins":wins,"losses":losses,"both_correct":sum(a[c] and b[c] for c in a),
            "both_wrong":sum(not a[c] and not b[c] for c in a),
            "exact_two_sided_p_descriptive":min(1,2*sum(comb(d,i) for i in range(min(wins,losses)+1))/2**d)}
def score(key,folder):
    rows=[]
    assert set(key)=={f"packet-{i}" for i in range(1,6)}
    for packet,expected in key.items():
        response=read(folder/f"{packet}.json")
        if set(response)!=set(expected):raise ValueError(f"{packet}: missing or extra items")
        for item,e in expected.items():
            r=response[item]
            if not isinstance(r,dict) or set(r)!={"choice","confidence"} or r["choice"] not in tuple("ABCD") or r["confidence"] not in CONF:
                raise ValueError(f"{packet}/{item}: malformed answer")
            rows.append({**e,"packet":packet,"item":item,"choice":r["choice"],"confidence":r["confidence"],"correct":r["choice"]==e["correct"]})
    real=[r for r in rows if r["stratum"]!="control"];controls=[r for r in rows if r["stratum"]=="control"]
    maps={a:{r["case"]:r["correct"] for r in real if r["arm"]==a} for a in ARMS}
    if len(real)!=100 or len(controls)!=20 or any(len(v)!=20 for v in maps.values()):raise ValueError("unmatched key")
    return {"real":{a:counts([r for r in real if r["arm"]==a]) for a in ARMS},
            "controls":{a:counts([r for r in controls if r["arm"]==a]) for a in ARMS},
            "by_stratum":{s:{a:counts([r for r in real if r["stratum"]==s and r["arm"]==a]) for a in ARMS}
                          for s in sorted({r["stratum"] for r in real})},
            "paired_vs_no_evidence":{a:paired(maps[a],maps["none"]) for a in ARMS if a!="none"},
            "named_grid_vs_other_evidence":{a:paired(maps["named_grid"],maps[a]) for a in ("json","ascii","palette")},
            "all_answers":rows}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("responses",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    a.out.write_text(json.dumps(score(read(HERE/"answer-key.json"),a.responses),indent=2)+"\n")
if __name__=="__main__":main()
