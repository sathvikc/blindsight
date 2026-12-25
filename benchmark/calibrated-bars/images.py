from urllib.request import Request,urlopen
from pathlib import Path
import json,hashlib,concurrent.futures
sources={
'cdc545-f1':'https://www.cdc.gov/nchs/images/databriefs/501-550/db545-fig1.png?_=46707',
'cdc545-f2':'https://www.cdc.gov/nchs/images/databriefs/501-550/db545-fig2.png?_=46709',
'cdc555-f1':'https://www.cdc.gov/nchs/images/databriefs/551-560/db555-fig1.png?_=49809',
'statcan-f1':'https://www150.statcan.gc.ca/n1/pub/89-652-x/2015008/c-g/c-g01-eng.gif',
'statcan-f2':'https://www150.statcan.gc.ca/n1/pub/89-652-x/2015008/c-g/c-g02-eng.gif',
'statcan-f3':'https://www150.statcan.gc.ca/n1/pub/89-652-x/2015008/c-g/c-g03-eng.gif',
'statcan-f4':'https://www150.statcan.gc.ca/n1/pub/89-652-x/2015008/c-g/c-g04-eng.gif',
'ons-f11':'https://www.ons.gov.uk/chartimage?uri=/peoplepopulationandcommunity/populationandmigration/internationalmigration/bulletins/longterminternationalmigrationprovisional/yearendingdecember2025/094c9d55',
'ons-f11-data':'https://www.ons.gov.uk/generator?uri=/peoplepopulationandcommunity/populationandmigration/internationalmigration/bulletins/longterminternationalmigrationprovisional/yearendingdecember2025/094c9d55&format=csv',
}
def fetch(t):
 name,url=t
 try:
  with urlopen(Request(url,headers={'User-Agent':'BlindsightBenchmark/1.0 research','Accept':'*/*'}),timeout=50) as r:
   data=r.read(15*1024*1024+1);mime=r.headers.get_content_type();final=r.geturl()
  if len(data)>15*1024*1024:raise ValueError('cap')
  ext={'image/gif':'gif','image/png':'png','image/svg+xml':'svg','text/csv':'csv','application/csv':'csv','application/octet-stream':'bin'}.get(mime,'bin')
  p=Path(name+'.'+ext);p.write_bytes(data);print(name,mime,len(data),final,flush=True)
  return dict(name=name,url=url,file=str(p),sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),mime=mime,final=final)
 except Exception as e:print(name,str(e),flush=True);return dict(name=name,url=url,error=str(e))
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:rows=list(ex.map(fetch,sources.items()))
Path('image-sources.json').write_text(json.dumps(rows,indent=2)+'\n')
