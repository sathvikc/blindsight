from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request,urlopen
import lxml.html,json,hashlib,concurrent.futures
P=Path(__file__).resolve().parent; I=P/'inputs';srcs={'w3c-one-header.html':'https://www.w3.org/WAI/tutorials/tables/one-header/','uswds.html':'https://designsystem.digital.gov/components/table/','mediawiki.html':'https://www.mediawiki.org/wiki/Help:Tables','nys.html':'https://designsystem.ny.gov/components/table/accessibility-build/'}
plans=[]
for n,u in srcs.items():
 s=lxml.html.fromstring((I/n).read_bytes());
 for i,link in enumerate(s.xpath('//link[@rel="stylesheet"]')):
  plans.append((n.replace('.html','')+'-'+str(i)+'.css',urljoin(u,link.get('href'))))
def go(args):
 n,u=args; f=I/n
 try:
  with urlopen(Request(u,headers={'User-Agent':'BlindSight public fixture research'}),timeout=30) as r:data=r.read(16*1024*1024+1)
  f.write_bytes(data);print(n,len(data),flush=True);return [n,u,hashlib.sha256(data).hexdigest(),None]
 except Exception as e: print(n,e,flush=True);return [n,u,None,str(e)]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:r=list(pool.map(go,plans))
(P/'assets.json').write_text(json.dumps({'source':srcs,'css':r},indent=2)+'\n')
