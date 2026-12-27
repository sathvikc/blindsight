"""Reacquire only named source files and verify exact frozen bytes."""
from pathlib import Path
import gzip,hashlib,json,sys,urllib.request
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True);here=Path(__file__).resolve().parent
m=json.load(gzip.open(here/'frozen.json.gz','rt'))
def fetch(url,p,sha=None,cap=8_000_000):
 if not p.exists():
  req=urllib.request.Request(url,headers={'User-Agent':'BlindSight research reproduction'})
  with urllib.request.urlopen(req,timeout=45) as r:data=r.read(cap+1)
  if len(data)>cap or (sha and hashlib.sha256(data).hexdigest()!=sha):raise ValueError('source changed: '+url)
  p.write_bytes(data)
 if sha:assert hashlib.sha256(p.read_bytes()).hexdigest()==sha,p.name
for r in m['files']:
 if 'url' in r:fetch(r['url'],root/r['file'],r['sha256'])
for n in ('worn_brick_wall','brick_wall_001'):
 fetch('https://api.polyhaven.com/files/'+n,root/(n+'-api.json'))
