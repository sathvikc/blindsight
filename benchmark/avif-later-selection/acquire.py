"""Reacquire only the explicitly licensed, hash-checked research samples."""
from pathlib import Path
import hashlib,json,sys,urllib.request
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
for r in json.loads(Path(__file__).with_name('input-manifest.json').read_text())['sources']:
 p=root/r['name']
 if not p.exists():
  request=urllib.request.Request(r['url'],headers={'User-Agent':'BlindSight research reproducibility'})
  with urllib.request.urlopen(request,timeout=35) as response:data=response.read(r['bytes']+1)
  if len(data)!=r['bytes'] or hashlib.sha256(data).hexdigest()!=r['sha256']:raise ValueError('source changed: '+r['url'])
  p.write_bytes(data)
 assert hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256'],r['name']
