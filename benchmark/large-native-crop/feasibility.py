"""Scratch only: compare bounded admitted native crop, old refusal and direct export."""
import sys,json,time,hashlib,os,resource,tempfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageFile
import blindsight
from blindsight import pixel_changes as px,color_regions as cr
from blindsight.context import load_measured_source,has_alpha_data,visual_rgba
P=Path(__file__).resolve().parent;O=P/'rasters'
def hwm():
 d={k:v.strip() for k,v in (x.split(':',1) for x in Path('/proc/self/status').read_text().splitlines() if ':' in x)}
 return {k:int(d[k].split()[0]) for k in ('VmRSS','VmHWM')}
def compact(result):
 return hashlib.sha256(json.dumps(result,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def crop_norm(box,w,h):return [box[0]/w,box[1]/h,box[2]/w,box[3]/h]
def native_mask(a,b,t=0):
 if t:
  d=cr.cv2.absdiff(a,b);m=cr.cv2.inRange(d,(0,0,0),(t,)*3);cr.cv2.bitwise_not(m,dst=m);return m
 return np.any(a!=b,axis=2).astype(np.uint8)
def summarized(measured):
 return {'changed_pixels':measured['matched_pixels'],'components':measured['components'],'regions_complete':measured['regions_complete'],'regions':measured['regions'],'changed_fraction':measured['matched_fraction']}
def strict_crop(im,size,box):
 gray_key,_,scope=load_measured_source(im,coordinate_frame='native')
 if scope is not None:return None,'animated_image'
 if im.size!=size:return None,'decoded_size_changed'
 if im.mode not in px._MODES:return None,'unsupported_mode'
 if has_alpha_data(im):
  rgba=visual_rgba(im,gray_key)
  if rgba.getchannel('A').getextrema()!=(255,255):return None,'nonopaque_image'
  return np.asarray(rgba.crop(box).convert('RGB')),None
 return np.asarray(im.crop(box).convert('RGB')),None
def candidate(first,second,box,t=0):
 # Scope intentionally scratch-only. Reuse existing source header checks by
 # temporarily changing the private cap in this isolated process, after checking
 # explicit local paths, source byte bound, format, dimensions and ROI area.
 fs=[Path(first),Path(second)]
 for i,p in enumerate(fs):
  if p.stat().st_size>cr._MAX_SOURCE_BYTES:return {'status':'abstain','reason':'source_bytes_cap','source':i}
 with Image.open(first) as a,Image.open(second) as b:
  size=a.size
  if a.size!=b.size:return {'status':'abstain','reason':'different_dimensions'}
  if max(size)>cr._MAX_SIDE or size[0]*size[1]>9_000_000:return {'status':'abstain','reason':'input_cap'}
  if box is None:return {'status':'abstain','reason':'explicit_crop_required'}
  actual=cr._crop_box(px.validate_crop(crop_norm(box,*size)),*size)
  if (actual[2]-actual[0])*(actual[3]-actual[1])>4_000_000:return {'status':'abstain','reason':'crop_cap'}
  if size[0]*size[1]>4_000_000 and any(x.format not in ('PNG','JPEG') for x in (a,b)):return {'status':'abstain','reason':'unsupported_large_source_format'}
  old=cr._MAX_PIXELS;cr._MAX_PIXELS=9_000_000
  try:
   for i,im in enumerate((a,b)):
    reason=px._header_reason(im)
    if reason is not None:return {'status':'abstain','reason':reason,'source':i}
  finally:cr._MAX_PIXELS=old
  left,why=strict_crop(a,size,actual)
  if why:return {'status':'abstain','reason':why,'source':0}
  a.close()
  right,why=strict_crop(b,size,actual)
  if why:return {'status':'abstain','reason':why,'source':1}
  b.close()
  m=native_mask(left,right,t);r=cr._measure_mask(m,1)
  return {'status':'compared' if r['regions_complete'] else 'component_cap','image_size':[left.shape[1],left.shape[0]],'region':{'original_width':size[0],'original_height':size[1],'box_pixels':list(actual)},**summarized(r)}
def direct_export(first,second,box,t=0):
 with tempfile.TemporaryDirectory() as d:
  paths=[]
  for i,p in enumerate((first,second)):
   with Image.open(p) as x:
    f=Path(d)/f'{i}.png';x.crop(box).convert('RGB').save(f);paths.append(f)
  r=blindsight.compare_pixel_changes(*paths,channel_tolerance=t)
  return {k:r[k] for k in ('status','changed_pixels','changed_fraction','components','regions_complete','regions','image_size')}
def normal(first,second,box,t=0):
 with Image.open(first) as im:w,h=im.size
 return blindsight.compare_pixel_changes(first,second,crop=None if box is None else crop_norm(box,w,h),channel_tolerance=t)
def inspect_crop(p,box):
 with Image.open(p) as im:w,h=im.size
 d=blindsight.extract(p,crop=crop_norm(box,w,h),modules=['stats'])
 return d.to_json()
if __name__=='__main__' and len(sys.argv)>1:
 plan=json.loads(sys.argv[1]);method=plan['method'];a=O/plan['a'];b=O/plan['b'];box=plan.get('crop');t=plan.get('tolerance',0)
 if 'caller_limit' in plan:Image.MAX_IMAGE_PIXELS=plan['caller_limit']
 calls=[];original_load=ImageFile.ImageFile.load
 def witnessed_load(self,*a,**kw):
  calls.append([self.format,list(self.size)]);return original_load(self,*a,**kw)
 ImageFile.ImageFile.load=witnessed_load
 pre=hwm();start=time.perf_counter()
 try:
  if method=='candidate':v=candidate(a,b,box,t)
  elif method=='direct_export':v=direct_export(a,b,box,t)
  elif method=='native':v=normal(a,b,box,t)
  elif method=='inspect':v=inspect_crop(a,box)
  else:raise ValueError(method)
 except Exception as e:v={'status':'error','type':type(e).__name__,'message':str(e)}
 elapsed=(time.perf_counter()-start)*1000;post=hwm();print(json.dumps({'plan':plan,'pre':pre,'post':post,'ms':elapsed,'result':v,'digest':compact(v),'opencv_threads':cr.cv2.getNumThreads(),'decoder_load_invocations':calls}))
