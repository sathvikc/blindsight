from urllib.request import Request,urlopen
from urllib.parse import urljoin
from pathlib import Path
import hashlib,json,re,concurrent.futures
from html.parser import HTMLParser
URLS={
'cdc545':'https://www.cdc.gov/nchs/products/databriefs/db545.htm',
'cdc555':'https://www.cdc.gov/nchs/products/databriefs/db555.htm',
'statcan':'https://www150.statcan.gc.ca/n1/pub/89-652-x/89-652-x2015008-eng.htm',
'ons':'https://www.ons.gov.uk/peoplepopulationandcommunity/populationandmigration/internationalmigration/bulletins/longterminternationalmigrationprovisional/yearendingdecember2025',
'eia':'https://www.eia.gov/totalenergy/data/annual/pdf/aer.pdf',
'justice':'https://assets.publishing.service.gov.uk/media/68e4c75adadf7616351e4e9f/JiN_Pocketbook_2025-10-04.pdf',
'owid':'https://ourworldindata.org/grapher/total-wealth-by-asset-group.png?time=2014&country=~OWID_WRL',
'owid-values':'https://ourworldindata.org/grapher/total-wealth-by-asset-group.csv?time=2014&country=~OWID_WRL',
}
def fetch(name,url):
 try:
  with urlopen(Request(url,headers={'User-Agent':'BlindsightBenchmark/1.0 research','Accept':'*/*'}),timeout=60) as r:
   b=r.read(100*1024*1024+1); typ=r.headers.get_content_type(); final=r.geturl()
  if len(b)>100*1024*1024:raise ValueError('cap')
  ext={'text/html':'html','application/pdf':'pdf','image/png':'png','text/csv':'csv'}.get(typ,'bin')
  p=Path(name+'.'+ext);p.write_bytes(b); print(name,typ,len(b),final,flush=True)
  return {'name':name,'url':url,'url_final':final,'file':str(p),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'mime':typ}
 except Exception as e:print(name,str(e),flush=True);return {'name':name,'url':url,'error':str(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex: rows=list(ex.map(lambda v:fetch(*v),URLS.items()))
Path('source-pages.json').write_text(json.dumps(rows,indent=2)+'\n')
class P(HTMLParser):
 def __init__(self):super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag in ('a','img') and (s:=a.get('href') or a.get('src')):
   if re.search(r'\.png|\.jpg|\.svg|\.csv|\.xls|chart|figure',s,re.I):self.links.append((tag,s,a.get('alt'),a.get('title')))
for row in rows:
 if row.get('mime')=='text/html':
  p=P();p.feed(Path(row['file']).read_text(errors='replace'));Path(row['name']+'-links.txt').write_text('\n'.join(str((tag,urljoin(row['url_final'],u),a,t)) for tag,u,a,t in p.links))

