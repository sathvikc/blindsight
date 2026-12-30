from pathlib import Path
from PIL import Image
import hashlib,json,sys,time
import numpy as np
from compare import bounded_rows,direct_cv,load
from oracle import result
from blindsight.color_regions import _native_rgb8_sample_reason,_MAX_SOURCE_BYTES
from blindsight.context import check_image_size
from blindsight.animation import animation_abstention_reason
from blindsight.pixel_changes import _opaque_rgb

def strict_load(c):
 paths=[Path(c[k])for k in ('query','reference')]
 for p in paths:
  if p.stat().st_size>_MAX_SOURCE_BYTES:return 'source_bytes_cap',None
 dims=[]
 for idx,p in enumerate(paths):
  with Image.open(p)as im:
   w,h=im.size;dims.append((w,h))
   if max(w,h)>(256 if idx==0 else 4096) or (idx and w*h>8_000_000):return 'input_cap',None
   reason=animation_abstention_reason(im)
   if reason:return reason,None
   if im.format not in ('PNG','JPEG'):return 'unsupported_format',None
   reason=_native_rgb8_sample_reason(im)
   if reason:return reason,None
   check_image_size(im)
 arrays=[]
 for p,size in zip(paths,dims):
  with Image.open(p)as im:
   a,reason=_opaque_rgb(im,size)
   if reason:return reason,None
  im.close()
  arrays.append(a)
 return 'admitted',arrays
def hwm():
 p=Path('/proc/self/status').read_text().splitlines()
 return {x.split(':')[0]:int(x.split()[1])for x in p if x.startswith(('VmHWM:','VmRSS:'))}
def main():
 cases=json.loads(Path('corpus-freeze.json').read_text())['cases']+json.loads(Path('derived-freeze.json').read_text())
 if len(sys.argv)>1:
  c=next(c for c in cases if c['id']==sys.argv[1]);mode=sys.argv[2];pre=hwm();start=time.perf_counter();status,a=strict_load(c)
  if status!='admitted':z={'status':status}
  else:
   q,r=a
   if mode=='rows':z=bounded_rows(q,r)
   else:z={'status':'complete',**result(direct_cv(q,r),q.shape)}
  print(json.dumps(dict(id=c['id'],mode=mode,pre=pre,post=hwm(),ms=(time.perf_counter()-start)*1000,result=z)));return
 for c in cases:
  status,a=strict_load(c)
  assert status==c['scope'],(c['id'],status,c['scope'])
  if a:assert all(np.array_equal(x,y)for x,y in zip(a,load(c)))
  print(c['id'],status)
if __name__=='__main__':main()
