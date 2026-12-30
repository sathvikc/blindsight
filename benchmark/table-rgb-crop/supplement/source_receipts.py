"""Fetch each frozen official source/stylesheet; stop rather than accept drift."""
from pathlib import Path
from urllib.request import Request,urlopen
import gzip,json,hashlib
P=Path(__file__).resolve().parent;I=P/'inputs';I.mkdir(exist_ok=True); A=json.loads((P/'assets.json').read_text());F=json.loads(gzip.decompress((P/'frozen-cases.json.gz').read_bytes()));hashes={k:v for c in F['cases'] for k,v in c['assets'].items()};records=[(n,u,hashes[n]) for n,u in A['source'].items()]+[(n,u,h) for n,u,h,error in A['css'] if h is not None]
for n,u,h in records:
 f=I/n
 if not f.exists():
  with urlopen(Request(u,headers={'User-Agent':'BlindSight public fixture research'}),timeout=60) as r:b=r.read(32*1024*1024+1)
  if hashlib.sha256(b).hexdigest()!=h:raise SystemExit(f'Source differs from freeze: {n}')
  f.write_bytes(b)
 assert hashlib.sha256(f.read_bytes()).hexdigest()==h,n
 print(n,h,u)
