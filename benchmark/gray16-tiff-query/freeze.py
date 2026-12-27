"""Freeze actual source hashes, raw sample masks and independent CCL before product changes."""
from pathlib import Path
import hashlib, json, sys, struct, gzip
import numpy as np
from PIL import Image
import tifffile, cv2
from scipy import ndimage

ROOT=Path(sys.argv[1]); ROOT.mkdir(exist_ok=True)
HERE=Path(__file__).parent
sha=lambda b:hashlib.sha256(b).hexdigest()
files=[]; cases=[]
# Default list frozen across every positive, includes no-match, tolerance and all pixels.
queries=[('#ffffff',0,1),('#000000',0,1),('#808080',0,1),('#080808',2,4),('#282828',4,16),('#111213',2,1),('#000000',255,1)]
def truth(gray,color,tol,k):
 c=np.array([int(color[i:i+2],16) for i in (1,3,5)],dtype=np.int16)
 mask=np.all(np.abs(gray.astype(np.int16)[...,None]-c)<=tol,axis=2)
 labels,n=ndimage.label(mask,structure=np.ones((3,3),np.uint8))
 counts=np.bincount(labels.ravel(),minlength=n+1)[1:]; ids=np.flatnonzero(counts>=k)
 regions=[]; h,w=gray.shape
 if len(ids)<=128:
  slices=ndimage.find_objects(labels)
  for i in ids:
   y,x=slices[i];regions.append(dict(box_pixels=[x.start,y.start,x.stop,y.stop],pixels=int(counts[i]),bbox=[x.start/w,y.start/h,x.stop/w,y.stop/h]))
  regions.sort(key=lambda r:(r['box_pixels'][1],r['box_pixels'][0],r['box_pixels'][3],r['box_pixels'][2],r['pixels']))
 count=int(mask.sum()); cap=len(ids)>128
 return dict(status='component_cap' if cap else 'measured' if count else 'no_match',matched_pixels=count,matched_fraction=count/(w*h),components=int(n),eligible_components=int(len(ids)),regions_complete=not cap,regions=regions,mask_sha256=sha(mask.astype(np.uint8).tobytes()),**({'reason':'too_many_eligible_components'} if cap else {}))
def record(p,scope,qs=queries,**meta):
 row=dict(file=p.name,scope=scope,sha256=sha(p.read_bytes()),bytes=p.stat().st_size,**meta); files.append(row)
 if scope=='positive':
  with tifffile.TiffFile(p) as t:
   page=t.pages[0];a=page.asarray()
   assert not t.is_bigtiff and len(t.pages)==1 and a.dtype.kind=='u' and a.dtype.itemsize==2 and a.ndim==2 and page.photometric==1 and page.tags.get(330) is None
   assert (page.tags.get(274) is None or page.tags[274].value==1)
   row.update(size=list(a.shape[::-1]),sample_sha256=sha(a.astype('<u2').tobytes()),compression=int(page.compression),endian=t.byteorder)
   if meta.get('origin') in ('new-actual','prior-actual'):
    raw=cv2.imread(str(p),cv2.IMREAD_UNCHANGED)
    assert raw is not None and raw.dtype==np.uint16 and np.array_equal(raw,a)
   gray=((a.astype(np.uint32)+128)//257).astype(np.uint8)
   row['gray8_sha256']=sha(gray.tobytes())
   proxy=p.with_suffix('.proxy.png'); Image.fromarray(gray).save(proxy)
   row['proxy_bytes']=proxy.stat().st_size
   for i,(color,tol,k) in enumerate(qs):cases.append(dict(id=f'{p.stem}-{i}',file=p.name,scope=scope,color=color,tolerance=tol,min_pixels=k,truth=truth(gray,color,tol,k)))
 else:
  for i,(color,tol,k) in enumerate(qs):cases.append(dict(id=f'{p.name}-{i}',file=p.name,scope=scope,color=color,tolerance=tol,min_pixels=k))
manifest=[
 ('sentinel.tif','positive','new-actual','56145db8d431d03718a0e082bf5e38dae2afe49eda54f6431ef208687c1be1b0','https://zenodo.org/records/21917533/files/B04.tif?download=1','https://zenodo.org/records/21917533','Thomas Burns Botchwey, Easy-EO; contains modified Copernicus Sentinel-2 L2A data 2023 (T33UUP, 2023-09-07), ESA, Microsoft Planetary Computer; Copernicus open data terms'),
 ('sedona.tif','positive','new-actual','970aaf685666d4b4f23e8d32321ac22330f3aeb8344cb87de8920fb0df624f39','https://raw.githubusercontent.com/apache/sedona-testing/main/data/raster/sentinel2.tif','https://apache.googlesource.com/sedona-testing/+/e507cd5b594e2f2b8b4fda568b5ece478490c3dd/data/raster/README.md','Contains modified ESA/Copernicus Sentinel-2 data, UTM 14N tile; Copernicus Sentinel Data Terms; Apache Sedona test distribution'),
 ('moon.tif','positive','prior-actual','e6668bec27fc9b8fbb02d198c7ddfb08eedeeb790167b494f95e6b34201da05e','https://assets.science.nasa.gov/content/dam/science/cds/svs/a000000/a004700/a004720/ldem_4_uint.tif','https://science.nasa.gov/svs/cgi-moon-kit/','NASA SVS Ernie Wright / LRO LOLA, public domain unless otherwise noted (https://science.nasa.gov/svs/svs-faq/)'),
 ('landsat.tif','refuse','new-actual','54cb5f7a0b6e2ab986ce6be3e3773faf8209fb0f0d963adff6fe6da731010b83','https://raw.githubusercontent.com/apache/sedona-testing/main/data/raster/landsat8.tif','https://apache.googlesource.com/sedona-testing/+/e507cd5b594e2f2b8b4fda568b5ece478490c3dd/data/raster/README.md','USGS/NASA Landsat 8 UTM46N crop; public domain; actual float32 not uint16'),
]
for name,scope,origin,digest,url,source,credit in manifest:
 p=ROOT/name;assert sha(p.read_bytes())==digest;record(p,scope,origin=origin,url=url,source=source,credit=credit)
a=np.tile(np.array([0,1,127,128,129,255,256,257,32767,32768,32769,65406,65407,65408,65534,65535],np.uint16),(9,1));a[1::2]=a[1::2,::-1]
ramp=np.arange(65536,dtype=np.uint16).reshape(256,256)
def write(name,array,scope='positive',qs=queries,**kw):
 p=ROOT/(name+'.tif');tifffile.imwrite(p,array,metadata=None,**kw);record(p,scope,qs=qs,origin='authored');return p
for endian in ('<','>'):
 for comp in (None,'deflate','lzw','packbits'):
  write(('le-' if endian=='<' else 'be-')+(comp or 'raw'),a,photometric='minisblack',byteorder=endian,compression=comp,rowsperstrip=3,extratags=[(274,'H',1,1,False)])
write('ramp',ramp,qs=[('#%02x%02x%02x'%(i,i,i),0,1) for i in range(256)]+queries[3:],photometric='minisblack')
write('one',np.array([[32768]],np.uint16),photometric='minisblack')
for orientation in range(2,9):write(f'orientation{orientation}',a,'refuse',photometric='minisblack',extratags=[(274,'H',1,orientation,False)])
for name,array,opts in [('gray8',(a>>8).astype(np.uint8),{}),('signed',a.view(np.int16),{}),('float',a.astype(np.float32),{}),('white',a,{'photometric':'miniswhite'}),('rgb16',np.repeat(a[...,None],3,axis=2),{'photometric':'rgb'}),('alpha16',np.stack((a,np.full_like(a,65535)),axis=-1),{'extrasamples':['unassalpha']}),('bigtiff',a,{'bigtiff':True})]:
 write(name,array,'refuse',**({'photometric':'minisblack'}|opts))
p=ROOT/'multi.tif'
with tifffile.TiffWriter(p) as t:t.write(a,metadata=None,photometric='minisblack');t.write(a[::-1],metadata=None,photometric='minisblack')
record(p,'refuse',origin='authored')
p=ROOT/'subifd.tif'
with tifffile.TiffWriter(p) as t:t.write(a,metadata=None,photometric='minisblack',subifds=1);t.write(a[::2,::2],metadata=None,photometric='minisblack',subfiletype=1)
record(p,'refuse',origin='authored')
base=bytearray((ROOT/'le-raw.tif').read_bytes());off=struct.unpack_from('<I',base,4)[0];n=struct.unpack_from('<H',base,off)[0];end=off+2+12*n
for name,raw in [('cyclic-raw',bytearray(base)),('truncated-raw',bytearray(base[:-24])),('invalid-orient',bytearray(base)),('duplicate-tag',bytearray(base)),('invalid-sample-format',bytearray(base)),('strip-alias',bytearray(base))]:
 tags={struct.unpack_from('<H',raw,i)[0]:i for i in range(off+2,end,12)}
 if name=='cyclic-raw':struct.pack_into('<I',raw,end,off)
 if name=='invalid-orient':struct.pack_into('<H',raw,tags[274]+8,9)
 if name=='duplicate-tag':struct.pack_into('<H',raw,tags[277],258)
 if name=='invalid-sample-format':struct.pack_into('<HHI',raw,tags[277],339,7,1)
 if name=='strip-alias':
  i=tags[273]; at=struct.unpack_from('<I',raw,i+8)[0];struct.pack_into('<I',raw,at,off)
 p=ROOT/(name+'.tif');p.write_bytes(raw);record(p,'refuse',qs=queries[:1],origin='authored-malformed')
for name,shape in [('side-cap',(1,4097)),('pixel-cap',(2000,2001))]:write(name,np.zeros(shape,np.uint16),'cap',qs=queries[:1],photometric='minisblack')
p=ROOT/'source-cap.tif';p.write_bytes(base);with_open=p.open('ab');with_open.truncate(32*1024*1024+1);with_open.close();record(p,'source-cap',qs=queries[:1],origin='authored')
for fmt in ('PNG','JPEG','GIF','WEBP','BMP'):
 p=ROOT/('old-'+fmt.lower()+'.'+fmt.lower());Image.fromarray((a>>8).astype(np.uint8)).save(p,format=fmt);record(p,'unchanged',qs=queries[:3],origin='authored')
result=dict(oracle={'tifffile':tifffile.__version__,'cv2':cv2.__version__},files=files,cases=cases)
(HERE/'frozen.json.gz').write_bytes(gzip.compress((json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode(),mtime=0))
print(len(files),len(cases),sha((HERE/'frozen.json.gz').read_bytes()))
