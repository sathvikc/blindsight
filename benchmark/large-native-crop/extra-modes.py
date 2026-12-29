"""Supplemental source-format compatibility controls frozen before scoring.
Not a replacement for real screenshots or the predeclared resource cohort.
"""
from pathlib import Path
import json,hashlib
import numpy as np
from PIL import Image
P=Path(__file__).resolve().parent;O=P/'rasters'
rng=np.random.default_rng(4451);w,h=4096,2197
a=rng.integers(1,255,(h,w),dtype=np.uint8);b=a.copy();b[::2,::2]=255
rows=[]
for mode in ('gray-key','palette-key','gray-alpha','gray1','gray-jpeg'):
 for side,x in [('a',a),('b',b)]:
  if mode=='gray-key':
   im=Image.fromarray(x);kwargs={'transparency':0}
  elif mode=='palette-key':
   im=Image.fromarray(x).convert('P');im.putpalette([z for k in range(256) for z in (k,255-k,k)]);kwargs={'transparency':0}
  elif mode=='gray-alpha':
   im=Image.fromarray(x).convert('LA');kwargs={}
  elif mode=='gray1':
   im=Image.fromarray(x).point(lambda v:255 if v>127 else 0).convert('1');kwargs={}
  else:im=Image.fromarray(x);kwargs={'quality':95}
  p=O/f'extra-{mode}-{side}.{"jpg" if mode=="gray-jpeg" else "png"}';im.save(p,**kwargs)
  rows.append({'mode':mode,'side':side,'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size,'size':[w,h]})
# True color PNG16 header control (raw 16-bit RGB source unsupported even if Pillow exposes RGB).
import struct,zlib
def chunk(t,d):return struct.pack('!I',len(d))+t+d+struct.pack('!I',zlib.crc32(t+d)&0xffffffff)
p=O/'extra-rgb16-header.png';p.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',w,h,16,2,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0'))+chunk(b'IEND',b''))
rows.append({'mode':'rgb16-header','file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size,'size':[w,h]})
with Image.open(O/'pure-retina-base.png') as im:im.save(O/'extra-webp.webp',lossless=True);im.convert('P').save(O/'extra-gif.gif')
for n in ('extra-webp.webp','extra-gif.gif'):
 p=O/n;rows.append({'mode':p.suffix[1:], 'file':n,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size,'size':[3840,2160]})
(P/'extra-modes-freeze.json').write_text(json.dumps(rows,indent=2)+'\n');print('extra freeze',hashlib.sha256((P/'extra-modes-freeze.json').read_bytes()).hexdigest())
