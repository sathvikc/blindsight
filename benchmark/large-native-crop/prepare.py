"""Freeze derived and bound controls before scoring, no oversized allocation beyond 9M."""
from pathlib import Path
import hashlib,json,struct,zlib
from PIL import Image
import numpy as np
P=Path(__file__).resolve().parent;O=P/'rasters';F=json.loads((P/'freeze.json').read_text());sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
rows=[]
for s in F['sources']:
 for r in s['captures']:
  p=O/r['raster'];assert sha(p)==r['sha256']
  if r['kind']=='retina' and r['mode'] in ('base','text'):
   dst=O/(p.stem+'-jpeg95.jpg')
   with Image.open(p) as im:im.convert('RGB').save(dst,quality=95,subsampling=0)
   rows.append({'id':s['id']+'-'+r['mode']+'-jpeg95','file':dst.name,'sha256':sha(dst),'bytes':dst.stat().st_size,'size':r['size'],'crop':r['crop']})
base=O/'pure-retina-base.png';edit=O/'pure-retina-text.png'
with Image.open(base) as im:
 rgba=im.convert('RGBA');rgba.save(O/'opaque-rgba.png');rgba.putpixel((0,0),(*rgba.getpixel((0,0))[:3],0));rgba.save(O/'outer-alpha.png')
with Image.open(edit) as im:im.convert('RGBA').save(O/'edited-rgba.png')
# native orientation tag differs, exactly equal encoded pixels since same JPEG quality/options.
with Image.open(base) as im:
 ex=Image.Exif();ex[274]=6;im.convert('RGB').save(O/'tagged-jpeg.jpg',quality=95,subsampling=0,exif=ex)
rng=np.random.default_rng(4450)
for id,w,h in [('old-cap',2000,1999),('large-cap',4096,2197)]:
 a=rng.integers(0,256,(h,w,3),dtype=np.uint8);b=a.copy()
 # actual high-fragmentation checkerboard changes inside 4M crop, outside unchanged.
 b[::2,::2,0]^=255
 Image.fromarray(a).save(O/f'{id}-a.png');Image.fromarray(b).save(O/f'{id}-b.png');del a,b
# Fully opaque alpha near source cap using same data; no random alpha (which would refuse).
with Image.open(O/'large-cap-a.png') as im:im.convert('RGBA').save(O/'large-cap-rgba-a.png')
with Image.open(O/'large-cap-b.png') as im:im.convert('RGBA').save(O/'large-cap-rgba-b.png')
# Synthetic overcap headers only; don't construct massive or unbounded rasters.
def chunk(t,d):return struct.pack('!I',len(d))+t+d+struct.pack('!I',zlib.crc32(t+d)&0xffffffff)
for id,w,h in [('side-over',4097,10),('area-over',4096,2198)]:
 (O/(id+'.png')).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0'))+chunk(b'IEND',b''))
# Source bytes cap checked before opening/decoding; sparse controlled file outside cap.
with (O/'bytes-over.png').open('wb') as f:f.write(b'not PNG');f.seek(32*1024*1024);f.write(b'\0')
# Truncated admitted actual source is not converted into evidence.
p=(O/'pure-retina-base.png').read_bytes();(O/'truncated.png').write_bytes(p[:len(p)//2])
for n in ('opaque-rgba.png','outer-alpha.png','edited-rgba.png','tagged-jpeg.jpg','old-cap-a.png','old-cap-b.png','large-cap-a.png','large-cap-b.png','large-cap-rgba-a.png','large-cap-rgba-b.png','side-over.png','area-over.png','bytes-over.png','truncated.png'):
 p=O/n;rows.append({'id':n,'file':n,'sha256':sha(p),'bytes':p.stat().st_size})
(P/'supplemental-freeze.json').write_text(json.dumps({'base_freeze_sha256':sha(P/'freeze.json'),'controls':rows},indent=2)+'\n');print('supplemental freeze',sha(P/'supplemental-freeze.json'))
