import urllib.request,urllib.parse,hashlib,concurrent.futures,subprocess
from pathlib import Path
from PIL import Image
SOURCES={
 'icons.png':('Icons example.png','LGPL-2.1+ Nuvola icon compilation'),
 'heart-knoll.svg':('3 of hearts.svg','Public domain Byron Knoll'),
 'spade-gw.svg':('Cards-6-Spade.svg','Public domain GW Simulations'),
 'heart-cburnett.svg':('Playing card heart 3.svg','CC BY-SA 3.0 Cburnett'),
 'heart-scan.jpg':('French Portrait card deck - 1850 - 4 of Hearts.jpg','Public domain 1850'),
 'spade-scan.jpg':('12 of spades.jpg','CC0 World Web Playing Card Museum'),
 'rectifier.png':('Bridge rectifier.png','Public domain simple geometry MichaelOReilly'),
 'diodebridge.png':('Diodebridge1.png','GFDL Roo72'),
 'fullwave.png':('Full-wave rectifier.png','GFDL'),
 'road.png':('Vienna Convention on Road Signs and Signals - Diagram 23.png','Public domain UN 1968'),
 'intersection.png':('Street Intersection diagram.PNG','CC BY-SA 2.5 H Padleckas'),
 'tangram.svg':('Simple h 3.svg','CC0 Nicu Buculei OpenClipArt') # extra independent deck, not tangram
}
def get(item):
 key,(n,lic)=item;n=n.replace(' ','_');h=hashlib.md5(n.encode()).hexdigest();url=f'https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(n)}'
 try:
  p=Path(key);p.write_bytes(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BlindsightBenchmark/1.0 research'}),timeout=35).read())
  if p.suffix=='.svg':
   name=p.with_suffix('.png');subprocess.run(['inkscape',str(p),'--export-type=png','--export-width=500','--export-background=white','--export-background-opacity=1','--export-filename='+str(name)],check=True,capture_output=True);im=Image.open(name)
  else:im=Image.open(key)
  print(key,im.size,flush=True);im.thumbnail((1050,1100));im.convert('RGB').save('view-'+p.stem+'.png')
 except Exception as e:print(key,e,flush=True)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:list(ex.map(get,SOURCES.items()))
# Controlled composite background only, not a natural repeated-occurrence test.
# Download separately as background.jpg from Wikimedia:
# File:Big Bend National Park PB112611.jpg — NPS photo, public domain.
