"""Retrieve only the exact public chart source files from the frozen manifest."""
import hashlib,json,sys,urllib.request
from pathlib import Path
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
for item in json.loads(Path(__file__).with_name('freeze.json').read_text())['sources']:
    if item['agency']=='synthetic':continue
    path=root/item['source_file']
    if path.exists():data=path.read_bytes()
    else:
        req=urllib.request.Request(item['source_url'],headers={'User-Agent':'BlindSight-research/0.29 (https://github.com/sathvikc/blindsight)'})
        with urllib.request.urlopen(req,timeout=90) as res:data=res.read(32*1024*1024+1)
    if len(data)>32*1024*1024 or hashlib.sha256(data).hexdigest()!=item['source_sha256']:raise ValueError(f"Source changed: {item['id']}")
    if not path.exists():path.write_bytes(data)
    print(item['id'],item['source_sha256'])
