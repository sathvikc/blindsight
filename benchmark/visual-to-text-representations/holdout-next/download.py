"""Retrieve only the frozen public original bytes. No source substitutions."""
import hashlib,json,sys,urllib.request
from pathlib import Path
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
for s in json.loads(Path(__file__).with_name('sources.json').read_text()):
    if 'synthetic' in s:continue
    path=root/s['file']
    if path.exists():data=path.read_bytes()
    else:
        req=urllib.request.Request(s['url'],headers={'User-Agent':'BlindSightResearch/1.0 (https://github.com/sathvikc/blindsight)'})
        with urllib.request.urlopen(req,timeout=90) as r:data=r.read(32*1024*1024+1)
    if len(data)>32*1024*1024 or hashlib.sha256(data).hexdigest()!=s['source_sha256']:raise ValueError('source bytes changed: '+s['id'])
    if not path.exists():path.write_bytes(data)
    print(s['id'],s['source_sha256'])
