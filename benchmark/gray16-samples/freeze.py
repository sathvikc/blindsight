"""Encode bounded literal PNG test files and freeze independent raw-sample hashes."""
from pathlib import Path
import hashlib,json,struct,subprocess,sys,zlib,urllib.parse
import numpy as np
from PIL import Image
root,out=map(Path,sys.argv[1:]);imgs=root/'images'
H=lambda b:hashlib.sha256(b).hexdigest()
def chunk(t,b):return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
sig=b'\x89PNG\r\n\x1a\n'
def png16(name,a,*,ct=0,interlace=0,before=(),after=()):
    h,w=a.shape[:2]
    passes=[(0,0,1,1)] if not interlace else [(0,0,8,8),(4,0,8,8),(0,4,4,8),(2,0,4,4),(0,2,2,4),(1,0,2,2),(0,1,1,2)]
    raw=b''.join(b'\0'+r.astype('>u2').tobytes() for x,y,dx,dy in passes for r in a[y::dy,x::dx] if len(r))
    parts=[(b'IHDR',struct.pack('>IIBBBBB',w,h,16,ct,0,0,interlace)),*before,(b'IDAT',zlib.compress(raw)),*after,(b'IEND',b'')]
    p=imgs/name;p.write_bytes(sig+b''.join(chunk(t,b) for t,b in parts));return p
def data(p):
    b=p.read_bytes();i=8;parts=[]
    while i+12<=len(b):
        n,t=struct.unpack_from('>I4s',b,i);parts.append(t.decode());i+=n+12
    return struct.unpack('>2I5B',b[16:29]),parts
def magick(p,depth=16):
    cmd=['magick','-limit','thread','1','-limit','memory','256MiB','-limit','map','512MiB',str(p),'+profile','*','-depth',str(depth),'-endian','MSB','gray:-']
    run=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True);assert not run.stderr,run.stderr
    return run.stdout
def record(p,origin,kind,**extra):
    row=dict(file=p.name,origin=origin,kind=kind,sha256=H(p.read_bytes()),bytes=p.stat().st_size,**extra)
    if p.suffix=='.png':
        (w,h,depth,ct,_,_,interlace),chunks=data(p);row.update(size=[w,h],depth=depth,color_type=ct,interlace=interlace,chunks=chunks)
        if kind=='positive':
            raw=magick(p);assert len(raw)==w*h*2
            a=np.frombuffer(raw,dtype='>u2')
            b=((a.astype(np.uint32)+128)//257).astype('uint8')
            row.update(raw_samples_sha256=H(raw),gray8_sha256=H(b.tobytes()))
    return row
sources=[]
for name,author in [('dirt','Charlotte Baglioni'),('rock_path','Amal Kumar'),('rock_face','Dario Barresi (processing), Greg Zaal (photography)'),('ground_grey','Rob Tuytel')]:
    x=json.load(open(root/(name+'-api.json')))['Displacement']['1k']['png'];p=imgs/(name+'.png')
    assert hashlib.md5(p.read_bytes()).hexdigest()==x['md5']
    sources.append(record(p,'actual-new','positive' if name!='ground_grey' else 'unchanged',asset_url=x['url'],source='https://polyhaven.com/a/'+name,license='CC0-1.0 https://polyhaven.com/license',credit=author,collection='Poly Haven photographed surface displacement maps'))
for name,filename,author,kind,origin in [
    ('film.png','Tri-x_400_grain1.png','Wiley.andrew.r','positive','actual-new'),
    ('linotype-distributor.png','Linotype_distributor.png','Mergenthaler Linotype Company, 1940; scanned Paul Koning','unchanged','actual-new'),
    ('linotype-regression.png','Linotype_mold_disk_(halftone_FFT_filter_version).png','scanned and cleaned by Paul Koning','positive','actual-prior-regression')]:
    m=hashlib.md5(filename.encode()).hexdigest()
    sources.append(record(imgs/name,origin,kind,asset_url='https://upload.wikimedia.org/wikipedia/commons/'+m[0]+'/'+m[:2]+'/'+urllib.parse.quote(filename),source='https://commons.wikimedia.org/wiki/File:'+urllib.parse.quote(filename),license='CC0-1.0' if name=='film.png' else 'Public domain (US)',credit=author,collection='Wikimedia Commons'))
rows=sources[:]
ramp=np.arange(65536,dtype=np.uint16).reshape(256,256)
bounds=np.array([0,1,127,128,129,255,256,257,32767,32768,32769,65406,65407,65408,65534,65535],dtype=np.uint16)
asym=np.tile(bounds,(11,1));asym[1::2]=asym[1::2,::-1]
# Genuine EXIF orientation 6: TIFF IFD0 little endian, one short tag.
exif=b'II*\0'+struct.pack('<I',8)+struct.pack('<H',1)+struct.pack('<HHI',274,3,1)+struct.pack('<H',6)+b'\0\0'+b'\0'*4
for name,a,opts in [('ramp.png',ramp,{}),('adam7.png',asym,{'interlace':1}),('oriented.png',asym,{'before':[(b'eXIf',exif)]}),('gamma-sbit.png',asym,{'before':[(b'gAMA',struct.pack('>I',45455)),(b'sBIT',b'\x0c')]}),('one-pixel.png',np.array([[32768]],np.uint16),{})]:
    p=png16(name,a,**opts);row=record(p,'literal','positive')
    assert row['raw_samples_sha256']==H(a.astype('>u2').tobytes()),name
    rows.append(row)
# No change to other image formats/alpha paths.
rgb=np.stack((asym,np.flip(asym,axis=1),asym//2),axis=-1)
for name,a,ct in [('rgb16.png',rgb,2),('gray-alpha16.png',np.stack((asym,65535-asym),axis=-1),4),('rgba16.png',np.concatenate((rgb,asym[...,None]),axis=-1),6)]:
    rows.append(record(png16(name,a,ct=ct),'literal','unchanged'))
for name,mode,fmt in [('gray8.png','L','PNG'),('gray16.tif','I;16','TIFF'),('gray16be.tif','I;16B','TIFF')]:
    vals=(asym>>8).astype('uint8') if mode=='L' else asym.astype('>u2' if mode=='I;16B' else '<u2')
    p=imgs/name;Image.fromarray(vals).save(p,format=fmt)
    rows.append(record(p,'literal','unchanged'))
for name,ct,a,key in [('key-gray16.png',0,asym,struct.pack('>H',32768)),('key-rgb16.png',2,rgb,struct.pack('>HHH',0,0,0))]:
    rows.append(record(png16(name,a,ct=ct,before=[(b'tRNS',key)]),'literal','refuse'))
rows.append(record(png16('late-key.png',asym,after=[(b'tRNS',b'\x80\0')]),'literal','refuse'))
# A single-frame APNG is not a still PNG even if Pillow calls it one frame.
actl=struct.pack('>II',1,0);h,w=asym.shape
fctl=struct.pack('>IIIIIHHBB',0,w,h,0,0,1,10,0,0)
rows.append(record(png16('single-apng16.png',asym,before=[(b'acTL',actl),(b'fcTL',fctl)]),'literal','unchanged'))
b=(imgs/'ramp.png').read_bytes();bad=bytearray(b);bad[29]^=1;p=imgs/'bad-ihdr-crc.png';p.write_bytes(bad);rows.append(record(p,'literal','refuse'))
# Oversize header, no allocation. Compressed content deliberately inconsistent.
p=imgs/'oversize.png';p.write_bytes(sig+chunk(b'IHDR',struct.pack('>IIBBBBB',65536,65536,16,0,0,0,0))+chunk(b'IEND',b''));rows.append(record(p,'literal','refuse'))
out.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),'frozen',H(out.read_bytes()))
