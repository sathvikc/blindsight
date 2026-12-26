"""Fetch only the pinned, attributed source files and verify their exact bytes."""
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

root = Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=True)
manifest = json.loads(Path(__file__).with_name("sources.json").read_text())
for source in manifest["sources"]:
    path = root / source["file"]
    if path.exists():
        data = path.read_bytes()
    else:
        request = urllib.request.Request(source["url"], headers={"User-Agent": "BlindSight-research/0.29 (https://github.com/sathvikc/blindsight)"})
        with urllib.request.urlopen(request, timeout=90) as response:
            data = response.read(100_000_001)
    if len(data) > 100_000_000 or hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError(f"Source bytes differ: {source['id']}")
    if not path.exists():
        path.write_bytes(data)
    print(source["id"], source["sha256"])
