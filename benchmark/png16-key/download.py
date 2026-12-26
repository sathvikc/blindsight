"""Fetch exact original source hashes; no third-party rasters are redistributed."""
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import Request,urlopen

sources=json.loads(Path(__file__).with_name("sources.json").read_text())["sources"]
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
for s in sources:
    path=out/s["file"]
    b=path.read_bytes() if path.exists() else urlopen(Request(s.get("source_url") or s["url"],
            headers={"User-Agent":"BlindSight public licensed image research"}),timeout=90).read(32*1024*1024+1)
    if hashlib.sha256(b).hexdigest()!=s["sha256"]:
        raise ValueError(f"source changed: {s['file']}")
    if not path.exists():path.write_bytes(b)
    print(s["file"])
