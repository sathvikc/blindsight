"""Research-only minimal decoder-native gate, intentionally not product code.

The bounded IFD0 witness observes only the terminal next pointer and simple layout
metadata. It does NOT validate arbitrary payload/strip intervals.
"""
import gzip,hashlib,json,struct,sys,time,warnings,resource
from pathlib import Path
import numpy as np,cv2,tifffile
from PIL import Image
from blindsight import measure_color_regions
from blindsight.context import gray16_visual_rgb,load_measured_source,_read_ifd0_orientation
from blindsight.color_regions import _measure
from blindsight.tiff_pages import _main_directory
from scipy import ndimage
HERE=Path(__file__).resolve().parent; ROOT=Path(sys.argv[1])
manifest=json.loads(gzip.decompress((HERE/'frozen.json.gz').read_bytes())); files={f['file']:f for f in manifest['files']}
sha=lambda b:hashlib.sha256(b).hexdigest()
cv2.setNumThreads(1)

def small_gate(im):
 if im.format!='TIFF' or im.is_animated is not False or im.tell()!=0:raise ValueError('not still TIFF')
 fp=im.fp;raw_pos=fp.tell()
 try:
  # Existing check verifies classic header and raw orientation tag entry.
  code=_read_ifd0_orientation(fp)
  if code not in (None,1) or code!=im.tag_v2.get(274):raise ValueError('not identity orientation')
  fp.seek(0);header=fp.read(8);endian='<' if header[:2]==b'II' else '>'
  offset=struct.unpack_from(endian+'I',header,4)[0];fp.seek(offset);count=struct.unpack(endian+'H',fp.read(2))[0]
  entries=fp.read(count*12);following=struct.unpack(endian+'I',fp.read(4))[0]
  if following:raise ValueError('not terminal main IFD')
  seen=set()
  for p in range(0,len(entries),12):
   tag,typ,n=struct.unpack_from(endian+'HHI',entries,p)
   if tag in seen:raise ValueError('duplicate tag')
   seen.add(tag)
   if tag in (330,338):raise ValueError('sub-IFD or extra samples')
   if tag in (258,262,277,339) and (typ!=3 or n!=1 or tag not in im.tag_v2):raise ValueError('unverified sample metadata')
  tags=im.tag_v2
  if tags.get(254,0)!=0 or tags.get(255,1)!=1 or tags.get(258)!=(16,) or tags.get(262)!=1 or tags.get(277,1)!=1 or tags.get(339,(1,))!=(1,):raise ValueError('unsupported layout')
 finally:fp.seek(raw_pos)

def direct(path,color,tol,k):
 if path.stat().st_size>32*1024*1024:return {'status':'abstain','reason':'source_bytes_cap'}
 with warnings.catch_warnings(record=True) as seen:
  warnings.simplefilter('always')
  with Image.open(path) as im:
   w,h=im.size
   if max(w,h)>4096 or w*h>4_000_000:return {'status':'abstain','reason':'input_cap'}
   small_gate(im)
   _,orient,frame=load_measured_source(im,coordinate_frame='native')
   if frame is not None or im.size!=(w,h) or (orient is not None and orient['code']!=1):raise ValueError('unsupported decoded frame')
   vis=gray16_visual_rgb(im)
   if vis is None or seen:raise ValueError('could not establish decoder samples')
   rgb=np.asarray(vis);c=tuple(int(color[i:i+2],16) for i in (1,3,5))
   result=_measure(rgb,c,tol,k)
   lower=tuple(max(0,v-tol) for v in c);upper=tuple(min(255,v+tol) for v in c)
   return dict(**result,mask_sha256=sha((cv2.inRange(rgb,lower,upper)>0).astype(np.uint8).tobytes()),gray8_sha256=sha(rgb[...,0].tobytes()))
def call(fn,*args,**kw):
 try:return fn(*args,**kw)
 except Exception as e:return {'error':type(e).__name__,'message':str(e)}
for f in files.values():assert sha((ROOT/f['file']).read_bytes())==f['sha256']
rows=[];strict={}
for c in manifest['cases']:
 p=ROOT/c['file'];args=(c['color'],c['tolerance'],c['min_pixels']);r={'id':c['id'],'scope':c['scope']}
 r['base']=call(measure_color_regions,p,args[0],tolerance=args[1],min_pixels=args[2]);
 if c['scope']=='positive':
  r['proxy']=call(measure_color_regions,p.with_suffix('.proxy.png'),args[0],tolerance=args[1],min_pixels=args[2]);
  r['prototype']=call(direct,p,*args)
  truth=c['truth'];assert all(r['proxy'].get(k)==v for k,v in truth.items() if k!='mask_sha256'),c['id']
  assert all(r['prototype'].get(k)==v for k,v in truth.items()),c['id']
  assert r['prototype']['gray8_sha256']==files[c['file']]['gray8_sha256']
 elif c['scope']!='unchanged':r['prototype']=call(direct,p,*args)
 rows.append(r)
for f in manifest['files']:
 if f['scope']=='positive' and f.get('origin') in ('new-actual','prior-actual'):
  p=ROOT/f['file'];strict[p.name]=call(_main_directory,bytearray(p.read_bytes()),0)
# Cost on actual real cases: direct once vs explicit independent conversion + existing query.
# Use each case's fixed #080808 tolerance2 min4, no timing of truth freeze.
cost=[]
for f in files.values():
 if f['scope']!='positive' or f.get('origin') not in ('new-actual','prior-actual'):continue
 p=ROOT/f['file'];runs=[]
 for repeat in range(5):
  t=time.perf_counter();d=direct(p,'#080808',2,4);a=time.perf_counter()
  with tifffile.TiffFile(p) as tiff:original=tiff.pages[0].asarray()
  gray=((original.astype(np.uint32)+128)//257).astype(np.uint8); proxy=ROOT/'cost-proxy.png';Image.fromarray(gray).save(proxy)
  b=time.perf_counter();m=measure_color_regions(proxy,'#080808',tolerance=2,min_pixels=4);end=time.perf_counter()
  runs.append(dict(direct_ms=(a-t)*1000,conversion_ms=(b-a)*1000,proxy_query_ms=(end-b)*1000,proxy_bytes=proxy.stat().st_size,direct_json_bytes=len(json.dumps({k:v for k,v in d.items() if not k.endswith('sha256')},separators=(',',':'))),proxy_json_bytes=len(json.dumps(m,separators=(',',':')))))
 cost.append(dict(file=p.name,runs=runs))
result=dict(pillow=Image.__version__,rows=rows,strict_selected_page=strict,cost=cost,combined_process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
Path(sys.argv[2]).write_bytes(gzip.compress((json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode(),mtime=0))
print('positive',sum(r['scope']=='positive' for r in rows),'abstention/negative results:')
for r in rows:
 if r['scope'] not in ('positive','unchanged') and ('error' not in r['prototype'] and r['prototype'].get('status')!='abstain'):
  print(r['id'],r['prototype']['status'],r['prototype'].get('matched_pixels'))
print('strict:',strict)
