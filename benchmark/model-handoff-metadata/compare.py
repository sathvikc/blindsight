"""Require only the previously observed neutral temporary-path errors to differ."""
import gzip,json,sys
from pathlib import Path

def read(path):
 p=Path(path)
 return json.loads(gzip.decompress(p.read_bytes()) if p.suffix==".gz" else p.read_bytes())
a,b=map(read,sys.argv[1:])
assert a["source_exif"]==b["source_exif"] and a["proxy"]==b["proxy"]
x={r["name"]:r for r in a["records"]};y={r["name"]:r for r in b["records"]}
assert x.keys()==y.keys()
expected=[k for k,v in x.items() if "TEMP_DIR_CANARY_93817" in v["canaries"]]
changed=[k for k in x if x[k]!=y[k]]
assert len(expected)==20 and set(changed)==set(expected)
for k in expected:
 assert x[k]["error"] and y[k]["error"]
 assert y[k]["actual_error"]=="error: could not process image: cannot identify image file '<temporary image>'"
assert not any("TEMP_DIR_CANARY_93817" in c for r in y.values() for c in r["canaries"])
assert a["temporary_files_remaining"]==b["temporary_files_remaining"]==[]
print(len(x),"records:",len(x)-len(changed),"exact,",len(changed),"expected error corrections; no temp canary.")
