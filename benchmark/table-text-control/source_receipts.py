"""Retrieve exact public sources for the frozen benchmark; refuse drift."""
from pathlib import Path
from urllib.request import urlopen, Request
import hashlib,json
P=Path(__file__).resolve().parent
for loc in (P,P/'supplement'):
 f=json.loads((loc/'freeze.json').read_text());inputs=loc/'inputs' if loc==P else loc;inputs.mkdir(exist_ok=True);goods={}
 for a in f['sources']:
  if loc==P:
   for url,name in a.get('assets',{}).items():
    if url.startswith('https://fixture.invalid/mdn/'):
     url='https://raw.githubusercontent.com/mdn/learning-area/'+f['mdn_commit']+'/'+url.split('/mdn/',1)[1].replace('advanced/','html/tables/advanced/',1) if '/mdn/advanced/' in url else 'https://raw.githubusercontent.com/mdn/learning-area/'+f['mdn_commit']+'/'+url.split('/mdn/',1)[1].replace('accessibility/css/','accessibility/css/',1)
    goods[name]=(url,a['source_sha256'][name])
  else:goods[a['source_file']]=(a['source'],a['source_sha256'])
 for name,(url,digest) in goods.items():
  file=inputs/name
  if not file.exists():
   with urlopen(Request(url,headers={'User-Agent':'BlindSight reproducible public fixture study'}),timeout=30) as response:raw=response.read(20*1024*1024+1)
   if hashlib.sha256(raw).hexdigest()!=digest:raise SystemExit(f'Upstream changed: {name}. Do not substitute for this frozen run.')
   file.write_bytes(raw)
  assert hashlib.sha256(file.read_bytes()).hexdigest()==digest, name
  print(name,digest,url)
