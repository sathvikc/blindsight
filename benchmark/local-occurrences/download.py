import urllib.request, urllib.parse, hashlib, concurrent.futures
from pathlib import Path
from PIL import Image
SOURCES={
'nautilus.png':('Nautilus-screenshot.png','GPL screenshot; Rugby471'),
'dolphin.png':('Dolphin File Manager v24.08.1.png','GPL screenshot; KDE contributors, Paowee'),
'synaptic.png':('Synaptic screenshot.png','GPL screenshot; Synaptic'),
'chess.png':('XBoard GNUChess.png','GPL screenshot; XBoard/GNU Chess teams, Aceballos'),
'network.png':('BasicDesignNetwork.png','GPL; GNOME High Contrast icon set, EngFajardo'),
'tree.png':('Topología-red-árbol.png','CC BY-SA 3.0; Rafax'),
'census.png':('1990 Questionnaire Sample.png','US federal government public domain'),
'ballot.jpg':('2021 Pennsylvania ballot measures sample ballot.jpg','Public domain, mechanical reproduction of public-domain text and shapes'),
'form.png':('Woman Suffrage Sample Ballot Chicago, 1912.png','Public domain, 1912'),
'net.jpg':('NetDiagram.jpg','CC BY-SA 3.0; D2techinfo')
}
def get(item):
 key,(n,lic)=item;n=n.replace(' ','_');h=hashlib.md5(n.encode()).hexdigest()
 url=f'https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(n)}'
 try:
  Path(key).write_bytes(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BlindsightBenchmark/1.0 research'}),timeout=30).read())
  im=Image.open(key);print(key,im.size,flush=True);im.thumbnail((1500,1100));im.convert('RGB').save('view-'+Path(key).stem+'.png')
 except Exception as e:print(key,e,flush=True)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:list(ex.map(get,SOURCES.items()))
