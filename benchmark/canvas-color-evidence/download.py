"""Fetch only licensed hash-pinned originals; no third-party raster is committed."""
from hashlib import sha256
import json,sys
from pathlib import Path
from urllib.request import Request,urlopen

out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
sources=json.loads(Path(__file__).with_name("sources.json").read_text())["sources"]
def acquire(path,url,digest):
    data=path.read_bytes() if path.exists() else urlopen(Request(url,headers={"User-Agent":"BlindSight public licensed image research"}),timeout=90).read(32*1024*1024+1)
    if sha256(data).hexdigest()!=digest:raise ValueError(f"source hash changed: {path.name}")
    if not path.exists():path.write_bytes(data)
for r in sources:
    acquire(out/r["file"],r["url"],r["sha256"])
    if "license_sha256" in r:acquire(out/(r["family"]+"-LICENSE.txt"),r["license_url"],r["license_sha256"])
    print(r["id"])
