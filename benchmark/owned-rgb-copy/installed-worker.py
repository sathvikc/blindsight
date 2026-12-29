"""Actual wheel benchmark; installed old/new modules, same interpreter and dependency files."""
from pathlib import Path
import sys,json,time,hashlib,inspect,os
import numpy as np
from PIL import Image
target=os.environ.get("BLINDSIGHT_RGB_TARGET")
assert target
sys.path.insert(0,target)
import blindsight
assert Path(blindsight.__file__).resolve().is_relative_to(Path(target).resolve())
from blindsight import context
P=Path(__file__).resolve().parent;F=json.loads((P/'freeze.json').read_text());plan=json.loads(sys.argv[1]);s=next(x for x in F['sources'] if x['id']==plan['id']);path=P/s['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==s['sha256'];assert blindsight.__version__==plan['expected_version']
# Process high-water mark observed immediately after the measured call, before additional proof hashing.
def hwm():
 d={k:v.strip() for k,v in (x.split(':',1) for x in Path('/proc/self/status').read_text().splitlines() if ':' in x)}
 return {k:int(d[k].split()[0]) for k in ('VmRSS','VmHWM')}
def sha(x):return hashlib.sha256(x).hexdigest()
def digest(v):return sha(json.dumps(v,sort_keys=True,separators=(',',':'),default=str).encode())
kw=plan.get('kwargs',{});job=plan['job'];pre=hwm();start=time.perf_counter()
try:
 if job=='context':result=context.load_context(str(path),composite_alpha=True,**kw)
 elif job=='pairwise-context':result=context.load_context(str(path),**kw)
 elif job=='ocr-context':result=context._load_ocr_context(str(path),**kw)
 else:result=blindsight.extract(str(path),**kw)
 ms=(time.perf_counter()-start)*1000;post=hwm();error=None
except Exception as e:
 ms=(time.perf_counter()-start)*1000;post=hwm();error={'type':type(e).__name__,'message':str(e).replace(str(path),path.name)};result=None
proof={}
if isinstance(result,(context.ImageContext,context._OCRContext)):
 c=result;a=c.pil;v=c.visual_pil;proof={'size':[c.width,c.height],'pil_mode':a.mode,'pil_class':type(a).__name__,'pil_format':a.format,'pil_info_sha256':digest(a.info),'pil_exif_sha256':digest(dict(a.getexif())),'visual_mode':v.mode,'visual_size':list(v.size),'visual_same_pil':v is a,'visual_sha256':sha(v.tobytes()),'image_view':c.image_view,'source_orientation':c.source_orientation,'source_page':c.source_page,'source_frame':c.source_frame,'color_view':c.color_view,'vis_info_sha256':digest(v.info)}
 if isinstance(result,context.ImageContext):
  rgb=c.rgb;gray=c.gray;proof.update(rgb_sha256=sha(rgb.tobytes()),gray_sha256=sha(gray.tobytes()),rgb_shape=list(rgb.shape),gray_shape=list(gray.shape),rgb_writeable=bool(rgb.flags.writeable),rgb_base=type(rgb.base).__name__,gray_writeable=bool(gray.flags.writeable))
  # An existing plugin may mutate ctx.pil; the already-returned working arrays
  # must remain snapshots independent of the source image, including no resize.
  if a.mode=='RGB':
   before=sha(rgb.tobytes());pv=a.getpixel((0,0));a.putpixel((0,0),tuple(255-x for x in pv));proof['rgb_unchanged_after_pil_mutation']=before==sha(rgb.tobytes());a.putpixel((0,0),pv)
else:
 if result is not None:
  j=result.to_json();j['source']=j['source'].replace(str(path),path.name,1);proof={'json_sha256':digest(j),'text_sha256':sha(result.to_text().replace(str(path),path.name,1).encode()),'metadata_sha256':digest({k:v for k,v in j.items() if k!='modules'}),'module_sha256':{k:digest(v) for k,v in j['modules'].items()},'face_evidence':j['modules'].get('faces'),'module_availability':{k:v['available'] for k,v in j['modules'].items()}}
print(json.dumps({'plan':plan,'source_hash':s['sha256'],'error':error,'wall_ms':ms,'pre':pre,'post':post,'package_target':Path(target).name,'proof':proof,'numpy':np.__version__,'pillow':Image.__version__,'package_version':blindsight.__version__}))
