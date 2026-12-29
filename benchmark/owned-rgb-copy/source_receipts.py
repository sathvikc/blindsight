"""Verify exact original public source bytes; refuse upstream drift."""
from pathlib import Path
import hashlib,json,gzip
from urllib.request import Request,urlopen
P=Path(__file__).resolve().parent;I=P/'inputs';I.mkdir(exist_ok=True)
freeze=json.loads(gzip.decompress((P/'freeze.json.gz').read_bytes()));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for s in freeze['sources'][:4]:
 name=Path(s['path']).name if 'download' in s else 'nist-99b.pdf';url=s.get('download',s['source']);expected=s['sha256'] if 'download' in s else s['source_sha256'];p=I/name
 if not p.exists():
  with urlopen(Request(url,headers={'User-Agent':'BlindSight public fixture research'}),timeout=60) as r:data=r.read(32*1024*1024+1)
  if hashlib.sha256(data).hexdigest()!=expected:raise SystemExit(f'Source differs from freeze: {name}')
  p.write_bytes(data)
 assert sha(p)==expected,name
 print(name,expected,url)
