from pathlib import Path
import struct,zlib,json,hashlib
import numpy as np
root=Path('fixtures')
def chunk(kind,raw):return struct.pack('!I',len(raw))+kind+raw+struct.pack('!I',zlib.crc32(kind+raw)&0xffffffff)
def image(name,a,depth,key=None,*,late=False):
 h,w=a.shape;row=[]
 for y in a:
  if depth==8:raw=y.astype('uint8').tobytes()
  else:
   b=np.zeros((w+8//depth-1)//(8//depth),np.uint8)
   for i,v in enumerate(y):b[i//(8//depth)]|=int(v)<<(8-depth*(1+i%(8//depth)))
   raw=b.tobytes()
  row.append(b'\0'+raw)
 ih=chunk(b'IHDR',struct.pack('!2I5B',w,h,depth,0,0,0,0));tr=chunk(b'tRNS',struct.pack('!H',key)) if key is not None else b'';idat=chunk(b'IDAT',zlib.compress(b''.join(row)));p=root/(name+'.png')
 p.write_bytes(b'\x89PNG\r\n\x1a\n'+ih+(idat+tr if late else tr+idat)+chunk(b'IEND',b''))
 return {'path':str(p),'depth':depth,'key':key,'expected_alpha_zero':0 if key is None else int(np.sum(a==(key&((1<<depth)-1)))),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'late':late}
manifest={}
for depth in (1,2,4,8):
 key=85 if depth==8 else 1
 a=np.tile(np.array([0,key],np.uint8),100)[None,:].repeat(200,axis=0)
 for label,k in [('opaque',None),('used',key),('zero',0),('unused',max(1,(1<<depth)-1))]:
  # For 1-bit no unused code exists if both codes used. Skip that duplicate.
  if label=='unused' and depth==1:continue
  n=f'd{depth}-{label}';manifest[n]=image(n,a,depth,k)
 if depth in (2,4):
  n=f'd{depth}-highbits';manifest[n]=image(n,a,depth,key|0x0100)
  # Valid key outside a unique 16×16 reference region.
  rng=np.random.default_rng(456+depth);b=rng.choice(np.array([0,2,3],np.uint8),size=(200,200))
  b[199,199]=1
  n=f'd{depth}-outside';manifest[n]=image(n,b,depth,1)
  n=f'd{depth}-unique-query';manifest[n]=image(n,b[12:28,20:36],depth,None)
  n=f'd{depth}-outside-opaque';manifest[n]=image(n,b,depth,None)
  n=f'd{depth}-late';manifest[n]=image(n,a,depth,key,late=True)
Path('fixture-freeze.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('freeze',len(manifest),hashlib.sha256(Path('fixture-freeze.json').read_bytes()).hexdigest())
