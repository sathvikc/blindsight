"""Explicit research-only acquisition; never substitute a changed source."""
from pathlib import Path
import hashlib,json,sys,urllib.request
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
m=json.loads(Path(__file__).with_name('frozen.json').read_text())
for site in m['capture']['sites']:
 for f in site['files']:
  p=root/f['file']
  if not p.exists():
   req=urllib.request.Request(f['url'],headers={'User-Agent':'BlindSight research reproduction'})
   with urllib.request.urlopen(req,timeout=35) as response:b=response.read(2_000_001)
   if len(b)>2_000_000 or hashlib.sha256(b).hexdigest()!=f['sha256']:raise ValueError('source changed: '+f['url'])
   p.write_bytes(b)
  assert hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256'],f['file']
