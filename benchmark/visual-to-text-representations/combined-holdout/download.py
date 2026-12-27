"""Fetch only the frozen source bytes; never substitute an image."""
import hashlib,json,sys,urllib.request
from pathlib import Path
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
for c in json.loads(Path(__file__).with_name('cases.json').read_text()):
 if c.get('control'):continue
 path=root/c['file']
 if path.exists():data=path.read_bytes()
 else:
  request=urllib.request.Request(c['url'],headers={'User-Agent':'BlindSightResearch/1.0 (https://github.com/sathvikc/blindsight)'})
  with urllib.request.urlopen(request,timeout=60) as response:data=response.read(32*1024*1024+1)
 if len(data)>32*1024*1024 or hashlib.sha256(data).hexdigest()!=c['sha256']:raise ValueError('source bytes changed: '+c['id'])
 if not path.exists():path.write_bytes(data)
 print(c['id'],c['sha256'])
