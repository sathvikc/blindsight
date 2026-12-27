"""Select fixed licensed source records and verify exact originals before any descriptor measurement."""
from pathlib import Path
import hashlib,json,urllib.parse,urllib.request,sys
from PIL import Image
HERE=Path(__file__).resolve().parent;BENCH=HERE.parent;ROOT=HERE.parents[1]
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
def read(p):return json.loads((BENCH/p).read_text())
rows=[]
def add(id,file,url,sha,page,credit,rights,group,opts=None):
 rows.append(dict(id=id,file=file,url=url,sha256=sha,page=page,credit=credit,rights=rights,group=group,options=opts or {}))
r=next(x for x in read('alpha-view/sources.json') if x['id']=='mars')
add('mars','mars.png',r['url'],r['sha256'],r['page'],r['license'],r['license'],'alpha')
r=next(x for x in read('region-retention/manifest.json')['sources'] if x['id']=='yellowstone')
add('yellowstone','yellowstone.jpg',r['url'],r['source_sha256'],r['page'],r['credit'],'USGS public domain','photo')
indexed=read('indexed-color/manifest.json')['cases']
for id,key,group in [('umbrellas','q18','photo'),('extranet','q16','diagram'),('museum-tools','q09','object')]:
 r=next(x['source'] for x in indexed if x['source']['id']==key)
 add(id,id+Path(r['file']).suffix,r['url'],r['source_sha256'],r['page'],r['rights_metadata'].get('Artist'),r['license'],group)
r=read('color-region-query/manifest.json')['sources']['cdc-562-2.png']
add('cdc-chart','cdc-chart.png',r['url'],r['sha256'],r['credit'],r['family'],r['rights'],'chart')
r=next(x for x in read('tiff-pages/sources.json') if x['id']=='arene')
add('archive','archive.tif',r['url'],r['sha256'],r['page'],r['credit'],r['rights'],'selected-page',{'page_index':50})
r=next(x for x in read('animation-frames/manifest.json') if x['id']=='gif-ball')
add('animation','animation.gif',r['url'],r['sha256'],r['page'],r['author'],r['license'],'selected-frame',{'frame_index':2})
r=next(x for x in read('gray16-samples/frozen.json') if x['file']=='dirt.png')
add('dirt','dirt.png',r['asset_url'],r['sha256'],'https://polyhaven.com/a/dirt','Charlotte Baglioni, Poly Haven','CC0','gray16')
r=next(x for x in read('display-coordinates/manifest.json') if x['id']=='flower')
name=Path(r['file']).name;h=hashlib.md5(name.encode()).hexdigest()
url=f'https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(name)}'
add('oriented','oriented.jpg',url,r['sha256'],r['url'],r['author'],r['license'],'display',{'coordinate_frame':'display'})
r=next(x for x in read('icc-display/sources.json')['sources'] if x['id']=='p3-rose')
add('icc-rose','icc-rose.jpg',r['url'],r['sha256'],r['page'],r['credit'],r['license'],'icc',{'color_mode':'icc-srgb'})
assert len(rows)==11 and len({r['sha256'] for r in rows})==11
for r in rows:
 p=out/r['file']
 if not p.exists():
  req=urllib.request.Request(r['url'],headers={'User-Agent':'BlindSightResearch/1.0 (https://github.com/sathvikc/blindsight)'})
  with urllib.request.urlopen(req,timeout=90) as f:data=f.read(32*1024*1024+1)
  assert len(data)<=32*1024*1024 and hashlib.sha256(data).hexdigest()==r['sha256'],r['id']
  p.write_bytes(data)
 assert hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256'],r['id']
 with Image.open(p) as im:
  r['encoded_size']=list(im.size);r['format']=im.format
 print(r['id'],r['sha256'],file=sys.stderr,flush=True)
controls=[]
for name,filename in [('qr','qr_code.png'),('receipt','receipt.png'),('table','price_table.png'),('chart','bar_chart.png'),('ui','app_ui.png')]:
 p=ROOT/'examples/images'/filename
 controls.append(dict(id=name,file=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),group='authored-control',options={}))
for name,size in [('blank',(180,120)),('strip',(3200,1))]:
 p=out/(name+'.png');Image.new('RGB',size,'white').save(p)
 controls.append(dict(id=name,file=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),group='generated-control',options={}))
print(json.dumps({'sources':rows,'controls':controls,'budgets':[256,400,600,800,1200,1600,2000,2400],'exhaustive_cap':3200},indent=2))
