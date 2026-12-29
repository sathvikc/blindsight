"""Actual installed batch counters, controls, timings; not a runtime dependency."""
from __future__ import annotations
import argparse,json,resource,statistics,time
from pathlib import Path
import cv2
from PIL import Image
from blindsight import measure_color_regions,measure_color_regions_batch
import blindsight.color_regions as cr

cv2.setNumThreads(1)
freeze=json.load(open("freeze.json"))
cases=[{**c,"queries":[{k:v for k,v in q.items() if v is not None} for q in c["queries"]]}
       for c in freeze["cases"]+freeze["controls"]]

def repeated(source,queries):
    return {"results":[measure_color_regions(source,**q) for q in queries]}

def batch(source,queries):
    return measure_color_regions_batch(source,queries)

def actual_counts():
    op=Image.open;ld=cr.load_measured_source
    proof=[]
    for c in cases:
        for mode,f in (("single",repeated),("batch",batch)):
            counts={"Image.open":0,"load_measured_source":0}
            def opened(*a,**k):
                counts["Image.open"]+=1
                return op(*a,**k)
            def loaded(*a,**k):
                counts["load_measured_source"]+=1
                return ld(*a,**k)
            Image.open=opened;cr.load_measured_source=loaded
            try:r=f(c["source"],c["queries"])
            finally:Image.open=op;cr.load_measured_source=ld
            proof.append(dict(case=c["id"],mode=mode,counts=counts,queries=len(r["results"]),
                              statuses=[x["status"] for x in r["results"]]))
    return proof

def errors():
    q=cases[0]["queries"][0]
    op=Image.open;ld=cr.load_measured_source;measure=cr._measure
    rows=[]
    negatives=[
        ("max-count","missing.png",[q]*9),
        ("invalid-later-option","missing.png",[q,{**q,"tolerance":False}]),
        ("aggregate","dust.png",[q]*8),
        ("physical-empty-later","bars.png",[q,{**q,"crop":[0,0,.0001,.0001]}]),
        ("missing-path","missing.png",[q,q]),
        ("directory",".",[q,q]),
        ("truncated","truncated.png",[q,q]),
        ("keyed16","keyed16.png",[q,q]),
    ]
    for case,source,queries in negatives:
        counts={"Image.open":0,"load_measured_source":0,"measure":0}
        def opened(*a,**k):
            counts["Image.open"]+=1
            return op(*a,**k)
        def loaded(*a,**k):
            counts["load_measured_source"]+=1
            return ld(*a,**k)
        def measured(*a,**k):
            counts["measure"]+=1
            return measure(*a,**k)
        Image.open=opened;cr.load_measured_source=loaded;cr._measure=measured
        try:batch(source,queries)
        except Exception as exc:rows.append(dict(case=case,error_type=type(exc).__name__,message=str(exc),counts=counts))
        else:raise AssertionError(case)
        finally:
            Image.open=op
            cr.load_measured_source=ld
            cr._measure=measure
        assert counts["measure"]==0
    assert rows[0]["counts"]==rows[1]["counts"]=={"Image.open":0,"load_measured_source":0,"measure":0}
    assert rows[2]["counts"]==rows[3]["counts"]=={"Image.open":1,"load_measured_source":0,"measure":0}
    for row,(_,source,queries) in zip(rows[4:],negatives[4:]):
        try:repeated(source,queries)
        except Exception as exc:
            assert (type(exc).__name__,str(exc))==(row["error_type"],row["message"])
        else:raise AssertionError(source)
    return rows

def timing(case,queries):
    funcs={"A1":repeated,"A2":repeated,"B":batch}
    for f in funcs.values():f(case["source"],queries)
    outcomes={k:[] for k in funcs}
    order=list(funcs)
    for i in range(9):
        for k in order[i%3:]+order[:i%3]:
            start=time.perf_counter_ns()
            funcs[k](case["source"],queries)
            outcomes[k].append((time.perf_counter_ns()-start)/1e6)
    return dict(samples_ms=outcomes,median_ms={k:statistics.median(v) for k,v in outcomes.items()})

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--rss",nargs=2)
    p.add_argument("--controls-only",action="store_true")
    a=p.parse_args()
    if a.rss:
        id,mode=a.rss;c=next(x for x in cases if x["id"]==id)
        (repeated if mode=="A" else batch)(c["source"],c["queries"])
        print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        return
    Path("installed-decode-counts.json").write_text(json.dumps(actual_counts(),indent=2)+"\n")
    Path("installed-errors.json").write_text(json.dumps(errors(),indent=2)+"\n")
    if a.controls_only:return
    out=[]
    for c in cases[:3]:
        r=dict(id=c["id"],multi=timing(c,c["queries"]),single=timing(c,c["queries"][:1]))
        out.append(r)
        print(r["id"],r["multi"]["median_ms"],r["single"]["median_ms"],flush=True)
    Path("installed-timings.json").write_text(json.dumps(out,indent=2)+"\n")

if __name__=="__main__":
    main()
