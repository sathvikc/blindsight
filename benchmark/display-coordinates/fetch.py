"""Fetch the six licensed Commons originals by filename and verify frozen hashes."""
from pathlib import Path
import hashlib,json,sys,urllib.parse,urllib.request

root=Path(sys.argv[1]);(root/'originals').mkdir(parents=True,exist_ok=True)
for row in json.loads(Path(__file__).with_name('manifest.json').read_text()):
    if row['kind']!='real':continue
    p=root/row['file']
    if not p.exists():
        h=hashlib.md5(p.name.encode()).hexdigest()
        url=f'https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(p.name)}'
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BlindSight evaluation research (github.com/sathvikc/blindsight)'}),timeout=60) as response:
            data=response.read()
        if hashlib.sha256(data).hexdigest()!=row['sha256']:
            raise ValueError(f'original changed: {p.name}')
        p.write_bytes(data)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:
        raise ValueError(f'original changed: {p.name}')
    print(row['id'],row['sha256'])
