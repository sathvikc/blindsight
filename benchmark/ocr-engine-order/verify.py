"""Score frozen confirmation and independently reproduced engine metadata."""
from pathlib import Path
import gzip,json,statistics,sys

root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent
def read(name):
    p=root/(name+".jsonl.gz")
    if p.exists():
        with gzip.open(p,"rt") as f:return {r["id"]:r for r in map(json.loads,f)}
    with (root/(name+".jsonl")).open() as f:return {r["id"]:r for r in map(json.loads,f)}
before,after=read("baseline"),read("candidate")
assert before.keys()==after.keys()
positives=[];synthetic=[];cases=[];times=[]
for id,new in after.items():
    old=before[id]
    assert new["available"]==old["available"] and new["ocr_calls"]==old["ocr_calls"],id
    if not new["available"]:
        cases.append(dict(id=id,kind=new["kind"],available=False,note=new["note"]));continue
    if new.get("empty"):
        assert old.get("empty") and new["word_count"]==old["word_count"]==0
        cases.append(dict(id=id,kind=new["kind"],empty=True,ocr_calls=new["ocr_calls"]));continue
    assert old["winning_observations_sha256"]==new["winning_observations_sha256"],id
    assert old["default_compatible_hash"]==new["default_compatible_hash"],id
    assert new["engine_groups_exact"] and new["engine_actual"]==new["engine_expected"],id
    assert new["raw_word"]==old["raw_word"] and new["anchor_hits"]==old["anchor_hits"],id
    d=dict(id=id,kind=new["kind"],family=new["family"],word_count=new["word_count"],line_count=new["line_count"],graded_lines=new["engine_actual"]["graded"],spatial_accuracy=new["spatial"]["accuracy"],engine_accuracy=new["engine_actual"]["accuracy"],topdown_accuracy=new["topdown"]["accuracy"],raw_word_accuracy=new["raw_word"]["accuracy"],anchors=new["anchor_hits"],ocr_calls=new["ocr_calls"])
    if d["engine_accuracy"] is not None and d["spatial_accuracy"] is not None:
        d["uplift"]=d["engine_accuracy"]-d["spatial_accuracy"]
    if new["kind"]=="positive":positives.append(d)
    if new["kind"]=="synthetic-positive":synthetic.append(d)
    if "grouping_seconds" in new:times.append(new["grouping_seconds"])
    cases.append(d)
assert len(positives)==5 and len({x["family"] for x in positives})==5
measurable=[x for x in positives if x["graded_lines"]>=20 and x["graded_lines"]>=.8*x["line_count"] and x["engine_accuracy"] is not None]
assert len(measurable)>=4
assert sum(x["engine_accuracy"]>=.9 for x in measurable)>=3
assert sum(x["uplift"]>=.1 for x in measurable)>=2
assert all(x["uplift"]>=-.05 for x in measurable)
gains=sorted(x["uplift"] for x in measurable)
leave_max=statistics.mean(gains[:-1]);assert leave_max>=.05
assert len(synthetic)==3 and all(x["engine_accuracy"] is not None and x["engine_accuracy"]>=.90 for x in synthetic)
print(json.dumps(dict(gate_pass=True,independent_measurable=len(measurable),independent_mean_spatial=statistics.mean(x["spatial_accuracy"] for x in measurable),independent_mean_engine=statistics.mean(x["engine_accuracy"] for x in measurable),mean_uplift_excluding_highest=leave_max,grouping_median_seconds={k:statistics.median(x[k] for x in times) for k in ("spatial","engine")},cases=cases),indent=2))
