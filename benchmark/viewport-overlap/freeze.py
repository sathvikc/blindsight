"""Record actual capture states and separately labeled controlled raster crops."""
from pathlib import Path
from PIL import Image,ImageDraw
import sys,json,hashlib,io
src=Path(sys.argv[1]);out=src/'shots'
raw=json.loads((src/'captures.json').read_text());assets=json.loads((src/'assets.json').read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
pairs=raw['pairs']
for p in pairs:
 if p['kind']=='identical' and p['first_sha']!=p['second_sha']:p['kind']='no_motion'
byfile={r['file']:r for r in raw['captures']}
for r in raw['captures']:assert sha(out/r['file'])==r['sha256'],r['file']
# Keep served/blocked resource inventories once per source/viewport, not
# dozens of repeated copies of the same URL list per screenshot.
groups={}
for r in raw['captures']:
 key=r['source']+':'+r['viewportLabel']
 groups[key]=dict(source=r['source'],url=r['url'],license=r['license'],category=r['category'],viewport=r['viewport'],served=r['servedAssets'],blocked=r['blockedAssets'],title=r['title'])
captures=[{k:v for k,v in r.items() if k not in ('servedAssets','blockedAssets','url','license','title')} for r in raw['captures']]
def add(name,a,b,d,kind,source,detail):
 ap=out/(name+'-a.png');bp=out/(name+'-b.png');a.convert('RGB').save(ap);b.convert('RGB').save(bp)
 w,h=a.size;n=h-abs(d) if d is not None else 0
 truth=None if kind!='controlled_positive' else dict(delta=d,first=[0,max(0,d),w,max(0,d)+n],second=[0,max(0,-d),w,max(0,-d)+n])
 pairs.append(dict(id=name,family='controlled',category='controlled',kind=kind,first=ap.name,second=bp.name,first_sha=sha(ap),second_sha=sha(bp),actual_delta=d,truth=truth,source=source,detail=detail))
def im(file):return Image.open(out/file).convert('RGB')
def crop_pair(name,file,y1,y2,h=480,jpeg=False,header=False):
 base=im(file);a=base.crop((0,y1,base.width,y1+h));b=base.crop((0,y2,base.width,y2+h))
 if header:
  fixed=base.crop((0,0,base.width,64));a.paste(fixed,(0,0));b.paste(fixed,(0,0))
 if jpeg:
  def encode(x):
   o=io.BytesIO();x.save(o,'JPEG',quality=96,subsampling=0);o.seek(0);return Image.open(o).convert('RGB')
  a,b=encode(a),encode(b)
 add(name,a,b,y2-y1,'controlled_positive',file,dict(crop_y=[y1,y2],height=h,jpeg_quality=96 if jpeg else None,fixed_overlay_height=64 if header else None))
crop_pair('crop-python','python-desktop-180.png',0,220)
crop_pair('crop-django-reverse','django-desktop-180.png',230,0)
crop_pair('crop-rust-mobile','rust-mobile-170.png',0,200)
crop_pair('crop-sqlite-short-overlap','sqlite-desktop-180.png',0,240,400)
crop_pair('crop-python-jpeg','python-desktop-180.png',12,213,jpeg=True)
crop_pair('crop-django-fixed-overlay','django-desktop-180.png',0,220,header=True)
base=im('python-desktop-180.png')
a=base.crop((0,0,800,480));b=base.crop((150,0,950,480))
add('horizontal-shift',a,b,None,'controlled_negative','python-desktop-180.png',{'horizontal_delta':150})
a=base.crop((0,0,base.width,300));b=base.crop((0,420,base.width,720))
add('controlled-no-overlap',a,b,420,'controlled_negative','python-desktop-180.png',{'crop_y':[0,420],'height':300})
a=Image.new('RGB',(390,480),'white');b=Image.new('RGB',(390,480),(245,245,245))
add('blank-contrast',a,b,None,'controlled_low_texture',None,{})
# Repeated authored text band, plus a small changed header; many offset
# hypotheses share the same pixels and cannot support a unique movement.
band=base.crop((0,200,base.width,280));a=Image.new('RGB',(base.width,480),'white')
for y in range(0,480,80):a.paste(band,(0,y))
b=a.copy();ImageDraw.Draw(b).rectangle((0,0,60,14),fill='black')
add('periodic-ambiguous',a,b,None,'controlled_ambiguous','python-desktop-180.png',{'repeat_band':[0,200,base.width,280]})
doc=dict(browser=raw['browser'],sandbox=raw['sandbox'],jsEnabled=raw['jsEnabled'],assets_manifest_sha256=sha(src/'assets.json'),sources=groups,captures=captures,pairs=pairs)
Path(__file__).with_name('freeze.json').write_text(json.dumps(doc,separators=(',',':'))+'\n')
