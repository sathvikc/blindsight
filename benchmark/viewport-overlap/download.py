"""Read public authored page snapshots and static same-site assets only."""
from urllib.request import Request,urlopen
from urllib.parse import urljoin,urlsplit,urldefrag
from html.parser import HTMLParser
from pathlib import Path
import re,json,hashlib,concurrent.futures
PAGES=[
 ('python','docs','https://docs.python.org/3.14/library/stdtypes.html','PSF License 2.0; Python docs'),
 ('python-other','docs','https://docs.python.org/3.14/library/functions.html','PSF License 2.0; Python docs'),
 ('rust','docs','https://doc.rust-lang.org/1.92.0/reference/expressions/operator-expr.html','MIT/Apache 2.0 Rust Reference'),
 ('sqlite','docs','https://www.sqlite.org/lang_select.html','SQLite authored documentation; public-domain release'),
 ('django','docs','https://docs.djangoproject.com/en/5.2/topics/db/queries/','BSD-3-Clause Django documentation'),
 ('bootstrap-dash','ui','https://getbootstrap.com/docs/5.3/examples/dashboard/','Bootstrap examples MIT; documentation CC BY 3.0'),
 ('bootstrap-other','ui','https://getbootstrap.com/docs/5.3/examples/checkout/','Bootstrap examples MIT; documentation CC BY 3.0'),
 ('uswds','ui','https://designsystem.digital.gov/components/table/','U.S. government USWDS code CC0/public domain; component documentation'),
]
# Same-origin and explicitly known static asset CDNs only.
allowed={urlsplit(x[2]).hostname for x in PAGES}|{'static.djangoproject.com','cdn.jsdelivr.net','designsystem.digital.gov'}
root=Path('sources');root.mkdir(exist_ok=True);manifest={}
def sha(data):return hashlib.sha256(data).hexdigest()
def get(url):
 req=Request(url,headers={'User-Agent':'BlindsightBenchmark/1.0 research','Accept':'*/*'})
 with urlopen(req,timeout=35) as f:
  data=f.read(8*1024*1024+1)
  if len(data)>8*1024*1024:raise ValueError('asset byte cap')
  return data,f.headers.get_content_type(),f.geturl()
def norm(base,value):
 if not value or value.startswith(('data:','blob:','#','javascript:')):return None
 u=urldefrag(urljoin(base,value))[0]
 return u if urlsplit(u).scheme=='https' and urlsplit(u).hostname in allowed else None
class Parse(HTMLParser):
 def __init__(self):super().__init__();self.assets=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='link' and ('stylesheet' in a.get('rel','').split() or a.get('as') in ('style','font')):
   self.assets.append(a.get('href'))
  if tag in ('img','source'):
   self.assets.append(a.get('src'))
   for p in a.get('srcset','').split(','):
    if p.strip():self.assets.append(p.strip().split()[0])
 def handle_startendtag(self,tag,attrs):self.handle_starttag(tag,attrs)
CSS=re.compile(r'url\(\s*[\'"]?([^\'")]+)[\'"]?\s*\)|@import\s+[\'"]([^\'"]+)[\'"]')
def fetch(url):
 if url in manifest:return []
 try:
  data,typ,final=get(url);filename=sha(data)+'.bin';(root/filename).write_bytes(data)
  manifest[url]={'file':filename,'sha256':sha(data),'mime':typ,'final_url':final,'bytes':len(data)}
  if typ=='text/html':
   p=Parse();p.feed(data.decode('utf-8','replace'));return [u for v in p.assets if (u:=norm(final,v))]
  if typ=='text/css':return [u for groups in CSS.findall(data.decode('utf-8','replace')) if (u:=norm(final,next(v for v in groups if v).strip()))]
  return []
 except Exception as e:
  print('miss',url,str(e),flush=True);manifest[url]={'error':str(e)};return []
for name,cat,url,lic in PAGES:
 queue=[url];seen=set();n=0
 while queue and n<150:
  batch=[]
  for u in queue:
   if u not in seen:seen.add(u);batch.append(u)
  queue=[]
  with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
   for assets in ex.map(fetch,batch):queue.extend(assets)
  n+=len(batch)
 print(name,manifest.get(url),len(seen),flush=True)
Path('assets.json').write_text(json.dumps({'pages':[{'name':n,'category':c,'url':u,'license':l} for n,c,u,l in PAGES],'assets':manifest},indent=2)+'\n')
