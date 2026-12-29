"""Scratch feasibility for bounded integer RGB8 threshold mask. No product edit."""
import sys,json,time,resource,hashlib,random
from pathlib import Path
import numpy as np,cv2
from PIL import Image
P=Path(__file__).resolve().parent
cv2.setNumThreads(1)
threshold=int(sys.argv[2]) if len(sys.argv)>2 else 16
def candidate(a,b,t):
 d=cv2.absdiff(a,b);mask=cv2.inRange(d,(0,0,0),(t,t,t));return cv2.bitwise_not(mask,dst=mask)
def numpy_direct(a,b,t):return (np.abs(a.astype(np.int16)-b.astype(np.int16)).max(axis=2)>t).astype(np.uint8)*255
def pillow_direct(a,b,t):
 from PIL import ImageChops
 d=ImageChops.difference(Image.fromarray(a),Image.fromarray(b));r,g,b=d.split();m=ImageChops.lighter(ImageChops.lighter(r,g),b);return np.asarray(m.point([0 if i<=t else 255 for i in range(256)]))
def rss():
 d={x.split(':')[0]:x.split(':')[1].strip() for x in Path('/proc/self/status').read_text().splitlines() if ':' in x}
 return {k:int(d[k].split()[0]) for k in ('VmRSS','VmHWM')}
def inputs(case):
 if case=='screenshot':
  return tuple(np.asarray(Image.open(P/'rasters'/x).convert('RGB')) for x in ('water-base.png','water-text-edit-jpeg95.jpeg'))
 if case=='roi':
  a,b=inputs('screenshot');return a[379:422,100:351],b[379:422,100:351]
 if case=='near-cap':
  rng=np.random.default_rng(4350);a=rng.integers(0,256,(1999,2000,3),dtype=np.uint8); b=rng.integers(0,256,a.shape,dtype=np.uint8);return a,b
 if case=='solid-cap':
  a=np.full((2000,2000,3),[216,57,51],dtype=np.uint8);b=a.copy();b[::8,::8,0]=230;return a,b
 raise ValueError(case)
if len(sys.argv)>1:
 case=sys.argv[1];method=sys.argv[3];a,b=inputs(case);pre=rss();t=time.perf_counter();v={'opencv':candidate,'numpy':numpy_direct,'pillow':pillow_direct}[method](a,b,threshold);elapsed=(time.perf_counter()-t)*1e3;post=rss();print(json.dumps({'case':case,'method':method,'threshold':threshold,'shape':list(a.shape),'pre':pre,'post':post,'ms':elapsed,'pixels':int(np.count_nonzero(v)),'sha256':hashlib.sha256(v.tobytes()).hexdigest()}));sys.exit()
# Exhaustive pairwise 8-bit channels, threshold edges and noncontiguous odd shape.
rng=np.random.default_rng(4351);checks=0
x,y=np.meshgrid(np.arange(256,dtype=np.uint8),np.arange(256,dtype=np.uint8));a=np.stack([x,y,x],axis=2);b=np.stack([y,x,x],axis=2)
for t in range(256):
 v=candidate(a,b,t);assert np.array_equal(v,numpy_direct(a,b,t));checks+=1
for h,w in ((1,1),(1,17),(17,1),(193,251)):
 a=rng.integers(0,256,(h*2,w*2,3),dtype=np.uint8);b=rng.integers(0,256,a.shape,dtype=np.uint8)
 for aa,bb in ((a,b),(a[::2,::2],b[::2,::2]),(a[::-1,::-1],b[::-1,::-1]),(a.transpose(1,0,2),b.transpose(1,0,2))):
  for t in (0,1,2,8,16,128,254,255):
   v=candidate(aa,bb,t);assert np.array_equal(v,numpy_direct(aa,bb,t));checks+=1
print('integer boundary comparisons',checks)
