"""Recompute gates from the archived records without running a detector."""
from __future__ import annotations

from collections import Counter
import gzip
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROUPS = ("photo", "graphic", "document", "screen")
rows = [r for r in json.loads((HERE / "manifest.json").read_text()) if r["split"] == "holdout"]
results = json.loads(gzip.decompress((HERE / "holdout.json.gz").read_bytes()))
assert len(rows) == len(results) == 201 and {r["id"] for r in rows} == results.keys()
counts = Counter(r["group"] for r in rows if r["kind"] == "positive" and r["group"] in GROUPS)
stats = {}
for method in next(iter(results.values())):
    s = Counter()
    for case in rows:
        entry = results[case["id"]][method]
        if case["kind"] == "challenge":
            continue
        if case["group"] == "synthetic":
            s["synthetic"] += int(entry["complete"])
            continue
        if entry["abstain"]:
            s["abstain_" + case["kind"]] += 1
        if case["kind"] == "negative":
            s["false"] += int(bool(entry["predictions"]))
            continue
        s["wrong"] += entry["wrong"]
        s["extra"] += entry["extra"]
        if entry["complete"]:
            s["success"] += 1
            s[case["group"]] += 1
            s["jpeg"] += int(case["query"].endswith(".jpg"))
    stats[method] = s

c = stats["candidate"]
best = max(s["success"] for m, s in stats.items() if m != "candidate" and s["false"] <= 1)
leaders = [m for m, s in stats.items()
           if m != "candidate" and s["false"] <= 1 and s["success"] == best]
stress = [r for r in json.loads((HERE / "stress.json").read_text()) if r["method"] == "candidate"]
assert len(stress) == 2 and sum(counts.values()) == 90
gates = {
    "complete": c["success"] >= .85 * 90,
    "families": all(c[g] >= .75 * counts[g] for g in GROUPS),
    "jpeg": c["jpeg"] >= .7 * 30,
    "leave_one_out": all(c["success"] - c[g] >= .8 * (90 - counts[g]) for g in GROUPS),
    "wrong_and_extra": max(c["wrong"], c["extra"]) <= 2,
    "abstentions": max(c["abstain_positive"], c["abstain_negative"]) <= .05 * 90,
    "false": c["false"] <= 1,
    "synthetic": c["synthetic"] == 4,
    "lead": c["success"] >= best + 5,
    "breadth": all(sum(c[g] > stats[m][g] for g in GROUPS) >= 2 for m in leaders),
    "resources": all(max(r["wall"], r["cpu"]) <= 1 and r["rssKiB"] <= 220 * 1024
                     for r in stress),
}
print(json.dumps(dict(stats=stats, leaders=leaders, lead=c["success"] - best, gates=gates),
                 indent=2, sort_keys=True))
