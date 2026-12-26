"""Fetch only the pinned/hash-frozen publicly licensed benchmark originals."""
from pathlib import Path
from urllib.request import Request,urlopen
import hashlib,json,sys

out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
manifest=json.loads(Path(__file__).with_name("sources.json").read_text())
def checked(b,expected):
    if hashlib.sha256(b).hexdigest()!=expected:raise ValueError("source hash changed")
    return b
for row in manifest["sources"]:
    f=out/row["file"]
    if f.exists():checked(f.read_bytes(),row["sha256"]);continue
    with urlopen(Request(row["url"],headers={"User-Agent":"BlindSight public licensed color benchmark"}),timeout=90) as r:
        data=r.read(32*1024*1024+1)
    f.write_bytes(checked(data,row["sha256"]))
    print(row["id"],flush=True)
prof=Path(sys.argv[2])
(out/manifest["profile_reference"]["file"]).write_bytes(
    checked(prof.read_bytes(),manifest["profile_reference"]["sha256"]))
