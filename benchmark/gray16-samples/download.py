"""Fetch only frozen public source files and verify their exact bytes."""
from pathlib import Path
import hashlib,json,sys,urllib.request
root=Path(sys.argv[1]);images=root/'images';images.mkdir(parents=True,exist_ok=True)
rows=json.loads(Path(__file__).with_name('frozen.json').read_text())
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'BlindSight evaluation research (github.com/sathvikc/blindsight)'})
    with urllib.request.urlopen(req,timeout=120) as response:return response.read()
for row in rows:
    if not row['origin'].startswith('actual-'):continue
    p=images/row['file'];b=p.read_bytes() if p.exists() else get(row['asset_url'])
    assert hashlib.sha256(b).hexdigest()==row['sha256'],row['file']
    if not p.exists():p.write_bytes(b)
    if row['collection'].startswith('Poly Haven'):
        name=p.stem;metadata=get('https://api.polyhaven.com/files/'+name);r=json.loads(metadata)['Displacement']['1k']['png']
        assert r['url']==row['asset_url'] and r['md5']==hashlib.md5(b).hexdigest()
        (root/(name+'-api.json')).write_bytes(metadata)
print('Exact published source inputs verified.')
