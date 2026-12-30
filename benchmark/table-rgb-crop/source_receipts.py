"""Fetch public originals into the local ignored input directory; refuse drift."""
from pathlib import Path
from urllib.request import Request, urlopen
import hashlib,json,gzip
P=Path(__file__).resolve().parent;I=P/'inputs';I.mkdir(exist_ok=True)
F=json.loads(gzip.decompress((P/'frozen-cases.json.gz').read_bytes()));expected={k:v for c in F['cases'] for k,v in c['assets'].items()}
URLs={
 'bootstrap.html':'https://getbootstrap.com/docs/5.3/content/tables/',
 'bootstrap.min.css':'https://getbootstrap.com/docs/5.3/dist/css/bootstrap.min.css',
 'bootstrap-site.css':'https://getbootstrap.com/docs/5.3/assets/_slug_.ZhhCqGDD.css',
 'datatables.html':'https://datatables.net/examples/styling/cell-border.html',
 'datatables-site.css':'https://datatables.net/media/css/site-examples.css?_=57381ab1d62a1b8e1364c557e1d01938',
 'datatables.css':'https://cdn.datatables.net/3.1.8/css/dataTables.dataTables.min.css',
 'datatables.js':'https://cdn.datatables.net/3.1.8/js/dataTables.min.js',
 'cms1502fc.pdf':'https://www.cms.gov/regulations-and-guidance/regulations-and-policies/quarterlyproviderupdates/downloads/dwnlds/cms1502fcpdf.pdf',
}
for name,url in URLs.items():
 p=I/name
 if not p.exists():
  with urlopen(Request(url,headers={'User-Agent':'BlindSight public fixture research'}),timeout=60) as r: data=r.read(32*1024*1024+1)
  if hashlib.sha256(data).hexdigest()!=expected[name]:raise SystemExit(f'Source differs from freeze: {name}')
  p.write_bytes(data)
 assert hashlib.sha256(p.read_bytes()).hexdigest()==expected[name],name
 print(name,expected[name],url)
