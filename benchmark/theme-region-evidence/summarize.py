"""Summarize the immutable measured rows; timings are descriptive."""
from collections import Counter
import gzip,json,statistics,sys
from pathlib import Path
path=Path(sys.argv[1])
raw=gzip.decompress(path.read_bytes()) if path.suffix==".gz" else path.read_bytes()
rows=[json.loads(s) for s in raw.splitlines()]
methods=list(dict.fromkeys(r["method"] for r in rows))
assert len(rows)==121*7 and len({(r["case"],r["method"]) for r in rows})==len(rows)
summary={}
for m in methods:
    a=[r for r in rows if r["method"]==m]
    def group(k):
        return Counter(r["verdict"] for r in a if r["kind"]==k)
    def grouped(keys):
        return {k:Counter(r["verdict"] for r in a if r["kind"]=="positive" and r[key]==k)
                for key,k in keys}
    s={"kinds":{k:group(k) for k in sorted({x["kind"] for x in a})},
       "positive_by_source":grouped([("source",s) for s in sorted({r["source"] for r in a if r["kind"]=="positive"})]),
       "positive_by_variant":grouped([("variant",s) for s in ("dark","shift","forced")]),
       "positive_reasons":Counter(r["result"].get("reason","none") for r in a if r["kind"]=="positive" and r["verdict"]!="correct"),
       "control_returns":[{"id":r["case"],"boxes":r["boxes"],"status":r["result"]["status"]} for r in a if r["verdict"]=="accepted_control"],
       "wrong_positives":[{"id":r["case"],"expected":r["expected"],"boxes":r["boxes"]} for r in a if r["kind"]=="positive" and r["verdict"]=="wrong_box"],
       "raw_maps_nonaxis":[r["case"] for r in a if r["quad"] is not None and not r["boxes"]],
       "milliseconds":{"median":statistics.median(r["elapsed_ms"] for r in a),"max":max(r["elapsed_ms"] for r in a)}}
    summary[m]=s
print(json.dumps(summary,indent=2))
