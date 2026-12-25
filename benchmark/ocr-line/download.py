import urllib.request,urllib.parse,hashlib,concurrent.futures
from pathlib import Path
from PIL import Image
SOURCES={
 'writer.png':('LibreOffice Writer.png','LGPL-3.0 screenshot; LibreOffice developers'),
 'gimp.png':('GIMP screenshot.png','CC BY-SA 3.0; HeWhoE'),
 'inkscape.png':('Inkscape 1.2.2 Screenshot Windows 11.png','CC BY-SA 4.0; Victor Erlund'),
 'noaa.png':('HATS Nitrous Oxide growth rate.png','Public domain; NOAA'),
 'telegram.jpg':('1909.09.30 Ah Louis front page.jpg','Public domain; Daily Telegram 1909'),
 'nutrition.jpg':('Nutrition Facts label with 94% saturated fat per serving.jpg','CC0'),
 'nps.jpg':('Please Stay on the Trail (077011c9-9b2a-4e9a-ba79-5c71a2b7e900).jpg','Public domain; National Park Service'),
 'stpauls.jpg':('StPauls01a.jpg','Public domain; 1907 postcard')
}
def get(kv):
 out,(name,license)=kv; name=name.replace(' ','_'); h=hashlib.md5(name.encode()).hexdigest();url=f'https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(name)}'
 try:
  Path(out).write_bytes(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BlindsightBenchmark/1.0 research'}),timeout=30).read()); im=Image.open(out); print(out, im.size,flush=True)
  im.thumbnail((1400,950)); im.save('view-'+Path(out).stem+'.png')
 except Exception as e:print(out,e,flush=True)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex: list(ex.map(get,SOURCES.items()))
