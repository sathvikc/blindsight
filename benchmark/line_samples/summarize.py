"""Recount frozen sample outcomes without changing labels."""
import json
from collections import Counter, defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent

def main():
    manifest={r["id"]:r for r in json.loads((HERE/"manifest.json").read_text())}
    summary={}
    for split in ("dev","confirm"):
        totals=defaultdict(Counter)
        results=[]
        for row in json.loads((HERE/(split+".json")).read_text()):
            case=manifest[row["id"]]
            assert len(row["conditional"])==len(case["samples"])
            c=Counter()
            mismatches=[]
            for expected,actual in zip(case["samples"],row["conditional"]):
                if expected["status"]=="unique":
                    if actual["status"]!="sample": state="abstained"
                    elif abs(actual["y"]-expected["y"])<=expected["tolerance"]: state="agreement"
                    else: state="mismatch"
                else:
                    state="nonunique_emitted" if actual["status"]=="sample" else "nonunique_no_midpoint"
                c[state]+=1
                if state=="mismatch":
                    mismatches.append({"expected":expected,"actual":actual})
            m=row["descriptor"]["modules"]
            regions=m["regions"]["data"]["regions"]
            target=case["rgb"]
            near=[r for r in regions if not r["background"] and
                  sum((int(r["hex"][i:i+2],16)-v)**2 for i,v in zip((1,3,5),target))<=70**2]
            results.append({"id":row["id"],"counts":dict(c),"mismatches":mismatches,
                            "near_color_nonbackground_regions":len(near),
                            "orientation_flags":m["structure"]["data"]["lines"],
                            "shape_count":m["shapes"]["data"]["count"],
                            "ocr_available":m["ocr"]["available"]})
            totals[case["kind"]].update(c)
        summary[split]={"totals":{k:dict(v) for k,v in totals.items()},"rows":results}
    print(json.dumps(summary,indent=2))

if __name__=="__main__":main()
