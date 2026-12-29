"""Fetch the four frozen, CC0 research originals and verify exact hashes."""
import hashlib,json,sys,urllib.request
from pathlib import Path

root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
for row in json.loads(Path(__file__).with_name('sources.json').read_text()):
    p=root/row['file']
    if not p.exists():
        request=urllib.request.Request(row['url'], headers={'User-Agent':'BlindSight research reproduction'})
        with urllib.request.urlopen(request,timeout=60) as response:
            data=response.read(row['bytes']+1)
        assert len(data)==row['bytes']
        assert hashlib.sha256(data).hexdigest()==row['sha256']
        p.write_bytes(data)
    assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256']
