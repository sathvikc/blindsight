"""Fetch only accepted public assets and verify every frozen file digest."""
import hashlib,json,sys,urllib.request
from pathlib import Path
here=Path(__file__).parent;root=Path(sys.argv[1]);root.mkdir(exist_ok=True)
for r in json.loads((here/'manifest.json').read_text()):
    if not r['url']:continue
    p=root/r['file'];p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():
        req=urllib.request.Request(r['url'],headers={'User-Agent':'BlindSight benchmark reproducibility/1.0'})
        with urllib.request.urlopen(req,timeout=60) as resp:data=resp.read(24*1024*1024+1)
        assert len(data)<=24*1024*1024
        p.write_bytes(data)
    assert hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256'],r['id']
(root/'commons.json').write_bytes((here/'commons-sources.json').read_bytes())
