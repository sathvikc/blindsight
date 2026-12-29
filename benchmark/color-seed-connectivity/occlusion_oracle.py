"""Replay the original scalar oracle functions against the separately frozen development addendum."""
import hashlib, json
from pathlib import Path
# Use the exact independent prior scalar implementation with no normal main loop.
source=Path("oracle.py").read_text().split("for p in f[\"plans\"]:",1)[0]
exec(compile(source,"oracle.py","exec"))
add=json.loads(Path("occlusion-addendum.json").read_text())
assert add["base_freeze_sha"]==out["freeze_sha256"]
results={}
for plan in add["plans"]:
    results[plan["id"]]=witness(*decode(plan["source"]),plan)
Path("occlusion-oracle.json").write_text(json.dumps(results,separators=(",",":"))+"\n")
for name,r in results.items():
    print(name,[(s["point"],s["group"]) for s in r["seeds"]])
