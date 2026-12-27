"""Independent original-sample truth and CCL; no BlindSight imports."""
from pathlib import Path
import hashlib,json,shutil,struct,subprocess,sys,zlib
import numpy as np,cv2
from PIL import Image
from scipy import ndimage
src,out=map(Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
here=Path(__file__).resolve().parent;old=json.loads((here.parent/'gray16-samples/frozen.json').read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def chunk(t,b):return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
sig=b'\x89PNG\r\n\x1a\n'
def png16(name,a,*,ct=0,interlace=0,before=(),after=()):
 h,w=a.shape[:2]
 passes=[(0,0,1,1)] if not interlace else [(0,0,8,8),(4,0,8,8),(0,4,4,8),(2,0,4,4),(0,2,2,4),(1,0,2,2),(0,1,1,2)]
 raw=b''.join(b'\0'+r.astype('>u2').tobytes() for x,y,dx,dy in passes for r in a[y::dy,x::dx] if len(r))
 parts=[(b'IHDR',struct.pack('>IIBBBBB',w,h,16,ct,0,0,interlace)),*before,(b'IDAT',zlib.compress(raw)),*after,(b'IEND',b'')]
 p=out/name;p.write_bytes(sig+b''.join(chunk(t,b) for t,b in parts));return p
files=[];cases=[]
def record(p,kind,**extra):
 b=p.read_bytes();row=dict(file=p.name,kind=kind,sha256=sha(b),bytes=len(b),**extra)
 if p.suffix=='.png':
  w,h,depth,ct,_,_,inter=struct.unpack('>2I5B',b[16:29]);i=8;names=[]
  while i+12<=len(b):n,t=struct.unpack_from('>I4s',b,i);names.append(t.decode());i+=n+12
  row.update(size=[w,h],depth=depth,color_type=ct,interlace=inter,chunk_types=sorted(set(names)))
 files.append(row);return row
def oracle(gray,color,tol,minimum):
 c=np.array([int(color[i:i+2],16) for i in (1,3,5)],dtype=np.int16);g=gray.astype(np.int16)
 mask=np.all(np.abs(g[:,:,None]-c)<=tol,axis=2)
 lab,n=ndimage.label(mask,structure=np.ones((3,3),np.uint8));counts=np.bincount(lab.ravel(),minlength=n+1)[1:];ids=np.flatnonzero(counts>=minimum);regions=[]
 if len(ids)<=128:
  slices=ndimage.find_objects(lab)
  for i in ids:
   y,x=slices[i];regions.append(dict(box_pixels=[x.start,y.start,x.stop,y.stop],pixels=int(counts[i])))
  regions.sort(key=lambda a:(a['box_pixels'][1],a['box_pixels'][0],a['box_pixels'][3],a['box_pixels'][2],a['pixels']))
 return dict(matched_pixels=int(mask.sum()),components=int(n),eligible_components=int(len(ids)),regions=regions,mask_sha256=sha(mask.astype(np.uint8).tobytes()))
default=[('#ffffff',0,1),('#000000',0,1),('#808080',0,1),('#343434',7,16),('#807f82',2,1),('#000000',255,1)]
def positive(row,p,queries=default,literal=None):
 w,h=row['size']
 raw=subprocess.run(['magick','-limit','thread','1',str(p),'+profile','*','-depth','16','-endian','MSB','gray:-'],capture_output=True,check=True)
 assert len(raw.stdout)==w*h*2 and not raw.stderr,(p,raw.stderr)
 a=np.frombuffer(raw.stdout,dtype='>u2').reshape(h,w)
 cv=cv2.imread(str(p),cv2.IMREAD_UNCHANGED);assert cv.dtype==np.uint16 and cv.ndim==2 and np.array_equal(cv,a)
 if literal is not None:assert np.array_equal(a,literal)
 gray=((a.astype(np.uint32)+128)//257).astype(np.uint8)
 row.update(raw_samples_sha256=sha(raw.stdout),gray8_sha256=sha(gray.tobytes()))
 for i,(color,tol,k) in enumerate(queries):
  cases.append(dict(id=f'{p.stem}-{i}',file=p.name,kind='positive',color=color,tolerance=tol,min_pixels=k,truth=oracle(gray,color,tol,k)))
def negative(row,queries=default[:3]):
 for i,(color,tol,k) in enumerate(queries):cases.append(dict(id=f'{row["file"]}-{i}',file=row['file'],kind=row['kind'],color=color,tolerance=tol,min_pixels=k))
for name,author in [('worn_brick_wall','Amal Kumar'),('brick_wall_001','Dimitrios Savva, Rob Tuytel')]:
 meta=json.load(open(src/(name+'-api.json')))['Displacement']['1k']['png'];p=out/(name+'.png');shutil.copyfile(src/p.name,p);assert hashlib.md5(p.read_bytes()).hexdigest()==meta['md5']
 row=record(p,'positive' if name=='worn_brick_wall' else 'unchanged',origin='new-actual',url=meta['url'],source='https://polyhaven.com/a/'+name,credit=author,license='CC0 https://polyhaven.com/license')
 if row['kind']=='positive':assert row['depth']==16 and row['color_type']==0;positive(row,p)
 else:negative(row)
for f in ('dirt.png','rock_path.png','linotype-regression.png','ground_grey.png','linotype-distributor.png'):
 oldrow=next(r for r in old if r['file']==f);p=out/f;shutil.copyfile(src/f,p);assert sha(p.read_bytes())==oldrow['sha256']
 row=record(p,oldrow['kind'],origin='prior-actual-regression',url=oldrow['asset_url'],source=oldrow['source'],credit=oldrow['credit'],license=oldrow['license'])
 if row['kind']=='positive':positive(row,p);assert row['raw_samples_sha256']==oldrow['raw_samples_sha256']
 else:negative(row)
ramp=np.arange(65536,dtype=np.uint16).reshape(256,256)
bounds=np.array([0,1,127,128,129,255,256,257,32767,32768,32769,65406,65407,65408,65534,65535],dtype=np.uint16)
asym=np.tile(bounds,(11,1));asym[1::2]=asym[1::2,::-1]
exif=b'II*\0'+struct.pack('<I',8)+struct.pack('<H',1)+struct.pack('<HHI',274,3,1)+struct.pack('<H',6)+b'\0\0'+b'\0'*4
profile=Path('/usr/share/color/icc/Gray.icc').read_bytes()
for name,a,opts in [('ramp.png',ramp,{}),('adam7.png',asym,{'interlace':1}),('oriented.png',asym,{'before':[(b'eXIf',exif)]}),('gamma-sbit.png',asym,{'before':[(b'gAMA',struct.pack('>I',45455)),(b'sBIT',b'\x0c')]}),('gray-icc.png',asym,{'before':[(b'iCCP',b'Gray\0\0'+zlib.compress(profile))]}),('one-pixel.png',np.array([[32768]],np.uint16),{})]:
 p=png16(name,a,**opts);row=record(p,'positive',origin='authored-control')
 if name=='gray-icc.png':row['profile_sha256']=sha(profile)
 q=[('#%02x%02x%02x'%(i,i,i),0,1) for i in range(256)]+default[3:] if name=='ramp.png' else default
 positive(row,p,q,literal=a)
rgb=np.stack([asym,np.flip(asym,axis=1),asym//2],axis=-1)
for name,a,ct in [('rgb16.png',rgb,2),('gray-alpha16.png',np.stack((asym,65535-asym),axis=-1),4),('rgba16.png',np.concatenate((rgb,asym[...,None]),axis=-1),6)]:
 negative(record(png16(name,a,ct=ct),'unchanged',origin='authored-control'))
gray8=Image.fromarray((asym>>8).astype(np.uint8))
for name,fmt in [('gray8.png','PNG'),('gray16.tif','TIFF'),('still.jpg','JPEG'),('still.gif','GIF'),('still.webp','WEBP'),('still.bmp','BMP')]:
 p=out/name;(Image.fromarray(asym) if fmt=='TIFF' else gray8).save(p,format=fmt)
 negative(record(p,'unchanged',origin='authored-control'))
for name,ct,a,key in [('key-gray16.png',0,asym,struct.pack('>H',32768)),('key-rgb16.png',2,rgb,struct.pack('>HHH',0,0,0))]:
 negative(record(png16(name,a,ct=ct,before=[(b'tRNS',key)]),'refuse',origin='authored-control'),default[:1])
negative(record(png16('late-key.png',asym,after=[(b'tRNS',b'\x80\0')]),'refuse',origin='authored-control'),default[:1])
h,w=asym.shape;fctl=struct.pack('>IIIIIHHBB',0,w,h,0,0,1,10,0,0)
negative(record(png16('single-apng16.png',asym,before=[(b'acTL',struct.pack('>II',1,0)),(b'fcTL',fctl)]),'unchanged',origin='authored-control'))
bad=bytearray((out/'ramp.png').read_bytes());bad[29]^=1;p=out/'bad-ihdr-crc.png';p.write_bytes(bad);negative(record(p,'refuse',origin='authored-control'),default[:1])
p=out/'large.png';Image.new('I;16',(2001,2000)).save(p);negative(record(p,'unchanged',origin='cap-control'),default[:1])
(out/'frozen.json').write_text(json.dumps(dict(files=files,cases=cases),indent=2)+'\n')
print('frozen',len(files),len(cases),sha((out/'frozen.json').read_bytes()))
