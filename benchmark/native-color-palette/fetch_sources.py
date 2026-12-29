"""Acquire the exact pinned public benchmark inputs only."""
from pathlib import Path
import hashlib,json,urllib.request
sources=json.loads(Path("sources.json").read_text())
Path("inputs").mkdir(exist_ok=True);Path("rasters").mkdir(exist_ok=True)
for name,meta in sources.items():
    req=urllib.request.Request(meta["url"],headers={"User-Agent":"BlindSight exact-color inventory reproducible public benchmark"})
    with urllib.request.urlopen(req,timeout=60) as response:data=response.read(meta["bytes"]+1)
    if hashlib.sha256(data).hexdigest()!=meta["sha256"]:raise SystemExit(f"Frozen input changed: {name}")
    Path("inputs",name).write_bytes(data);print(name,len(data),meta["sha256"])
