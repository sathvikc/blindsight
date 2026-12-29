"""Acquire only pinned licensed inputs; no silent benchmark update."""
from pathlib import Path
import hashlib,json,urllib.request
src=json.loads(Path("sources.json").read_text())
Path("inputs").mkdir(exist_ok=True)
Path("rasters").mkdir(exist_ok=True)
for key,meta in src.items():
    req=urllib.request.Request(meta["url"],headers={"User-Agent":"BlindSight public licensed raster evidence; https://github.com/sathvikc/blindsight"})
    with urllib.request.urlopen(req,timeout=60) as response:
        data=response.read(meta["bytes"]+1)
    if hashlib.sha256(data).hexdigest()!=meta["sha256"]:
        raise SystemExit(f"Frozen source changed: {key}. Do not overwrite the study.")
    Path(meta["file"]).write_bytes(data)
    print(key,len(data),meta["sha256"])
