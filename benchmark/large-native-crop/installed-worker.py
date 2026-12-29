"""Fresh-process installed native candidate measurement; source reads witnessed."""
from pathlib import Path
import sys,json,time,hashlib,os
from PIL import Image,ImageFile
target=os.environ.get("BLINDSIGHT_BENCH_TARGET")
if target:sys.path.insert(0,target)
import blindsight
if target:assert Path(blindsight.__file__).resolve().is_relative_to(Path(target).resolve())
from blindsight import color_regions as cr
P=Path(__file__).resolve().parent;O=P/'rasters'
def hwm():
 d={k:v.strip() for k,v in (x.split(':',1) for x in Path('/proc/self/status').read_text().splitlines() if ':' in x)}
 return {k:int(d[k].split()[0]) for k in ('VmRSS','VmHWM')}
plan=json.loads(sys.argv[1]);kw={}
if 'normalized_crop' in plan:kw['crop']=plan['normalized_crop']
elif plan.get('crop') is not None:
 w,h=plan['size'];x0,y0,x1,y1=plan['crop'];kw['crop']=[x0/w,y0/h,x1/w,y1/h]
if 'tolerance' in plan:kw['channel_tolerance']=plan['tolerance']
if 'sample_mode' in plan:kw['sample_mode']=plan['sample_mode']
if 'caller_limit' in plan:Image.MAX_IMAGE_PIXELS=plan['caller_limit']
calls=[];opens=[];original_load=ImageFile.ImageFile.load;original_open=Image.open
def witnessed_load(self,*a,**kw):
 calls.append([self.format,list(self.size)]);return original_load(self,*a,**kw)
def witnessed_open(fp,*a,**kw):
 opens.append(Path(fp).name if isinstance(fp,(str,Path)) else "<stream>");return original_open(fp,*a,**kw)
ImageFile.ImageFile.load=witnessed_load;Image.open=witnessed_open
def pss():
 d={k:v.strip() for k,v in (x.split(':',1) for x in Path('/proc/self/smaps_rollup').read_text().splitlines() if ':' in x)}
 return {k:int(d[k].split()[0]) for k in ('Rss','Pss','Pss_Anon','Pss_File','Private_Clean','Private_Dirty') if k in d}
pre=hwm();pre_pss=pss();start=time.perf_counter()
try:v=blindsight.compare_pixel_changes(O/plan['a'],O/plan['b'],**kw)
except Exception as e:v={'status':'error','type':type(e).__name__,'message':str(e).replace(str(P.parent)+'/', '')}
elapsed=(time.perf_counter()-start)*1000;post=hwm()
print(json.dumps({'version':blindsight.__version__,'plan':plan,'pre':pre,'pre_pss':pre_pss,'post':post,'ms':elapsed,'result':v,'digest':hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'opencv_threads':cr.cv2.getNumThreads(),'package_origin':('common-target/'+Path(target).name) if target else 'installed-env','image_open_invocations':opens,'decoder_load_invocations':calls}))
