"""Check exact coordinate fidelity to the pre-existing JSON line boxes."""
from pathlib import Path
import hashlib,json,sys

base,candidate,out=map(Path,sys.argv[1:])
a=json.loads(base.read_text());b=json.loads(candidate.read_text())
assert a["fixtures"]==b["fixtures"] and a["unavailable_sha256"]==b["unavailable_sha256"]
summary=[]
for x,y in zip(a["records"],b["records"]):
    for key in ("id","args","size","descriptor_sha256","prefix_sha256","default_sha256"):
        assert x[key]==y[key],(x["id"],key)
    assert len(x["lines"])==len(y["lines"])
    s={"id":x["id"],"lines":len(x["lines"]),"eligible":0,"oracle_refused":0,"old_exact":0,"old_refused":0,
       "old_clipped":0,"candidate_exact":0,"max_edge_delta":0,"old_bytes":x["positions_bytes"],"new_bytes":y["positions_bytes"]}
    for old,new in zip(x["lines"],y["lines"]):
        assert old["reported"]==[float(f"{v:.2f}") for v in old["json"]]
        assert new["reported"]==new["json"]
        assert all(old[k]==new[k] for k in ("i","text_sha256","json","oracle_pixels","old_pixels"))
        assert old["reported_pixels"]==old["old_pixels"] and new["reported_pixels"]==new["oracle_pixels"]
        oracle=old["oracle_pixels"];before=old["old_pixels"]
        if oracle is None:
            s["oracle_refused"]+=1;continue
        s["eligible"]+=1;s["candidate_exact"]+=1
        if before==oracle:s["old_exact"]+=1
        elif before is None:s["old_refused"]+=1
        else:
            if before[0]>oracle[0] or before[1]>oracle[1] or before[2]<oracle[2] or before[3]<oracle[3]:s["old_clipped"]+=1
            s["max_edge_delta"]=max(s["max_edge_delta"],max(abs(v-u) for v,u in zip(before,oracle)))
    assert s["new_bytes"]-s["old_bytes"]==4*s["lines"]
    assert len(x["samples"])==len(y["samples"])
    for before,after in zip(x["samples"],y["samples"]):
        assert before["i"]==after["i"]
        line=x["lines"][before["i"]]
        assert not after["isError"] and after["region"]["box_pixels"]==line["oracle_pixels"]
        if line["old_pixels"] is None:assert before["isError"]
        else:assert not before["isError"] and before["region"]["box_pixels"]==line["old_pixels"]
    s["actual_crops"]=len(y["samples"])
    summary.append(s)
for x,y in zip(a["modes"],b["modes"]):
    for key in ("protocol","strict","prefix_sha256","default_sha256"):assert x[key]==y[key]
    assert x["positions_sha256"]!=y["positions_sha256"]
real=[r for r in summary if r["id"] in ("cdc","nist","gnome")]
assert sum(r["old_refused"] for r in real)==2 and sum(r["old_clipped"] for r in real)==184
receipt={"base_sha256":hashlib.sha256(base.read_bytes()).hexdigest(),"candidate_sha256":hashlib.sha256(candidate.read_bytes()).hexdigest(),"rows":summary,
         "real_totals":{k:sum(r[k] for r in real) for k in ("lines","eligible","old_exact","old_refused","old_clipped","candidate_exact","actual_crops")},
         "all_actual_crops":sum(r["actual_crops"] for r in summary),"protocol_modes_exact_nonpositions":4}
out.write_text(json.dumps(receipt,indent=2)+"\n");print(receipt["real_totals"],"all actual crops",receipt["all_actual_crops"])
