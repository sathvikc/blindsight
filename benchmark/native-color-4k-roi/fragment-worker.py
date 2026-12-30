"""Fresh local process: actual color API + direct export / bounded scratch source variants."""
from pathlib import Path
import sys,os,json,time,hashlib,tempfile
from PIL import Image
import numpy as np
T=os.environ['BLINDSIGHT_COLOR_TARGET'];sys.path.insert(0,T)
import blindsight
from blindsight import color_regions as C,color_palette as P,pixel_changes as PC
from blindsight.context import load_measured_source,has_alpha_data,visual_rgba
assert Path(blindsight.__file__).resolve().is_relative_to(Path(T).resolve())
root=Path(__file__).resolve().parent.parent;here=root/'color-roi4k-study';c=next(x for x in json.loads((here/'fragmentation-freeze.json').read_text())['cases'] if x['id']==sys.argv[1]);job,mode=sys.argv[2:4];src=root/c['source'];h=hashlib.sha256()
with src.open('rb') as f:
 for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
assert h.hexdigest()==c['source_sha'];W,H=c['size'];boxes=[c['box']] if job!='batch' else [c['box'],c['box2']]; colors=[c['colors'][0]] if job!='batch' else c['colors'][:2];normalized=[[x/W,y/H,X/W,Y/H] for x,y,X,Y in boxes];queries=[dict(color=k,crop=n) for k,n in zip(colors,normalized)]
assert all(list(C._crop_box(n,W,H))==box for n,box in zip(normalized,boxes));assert all((X-x)*(Y-y)<=4_000_000 for x,y,X,Y in boxes);assert sum((X-x)*(Y-y) for x,y,X,Y in boxes)<=8_000_000;assert src.stat().st_size<=32*1024*1024

def rss():return {a.split(':')[0]:int(a.split()[1]) for a in Path('/proc/self/status').read_text().splitlines() if a.startswith(('VmHWM:','VmRSS:'))}
def digest(o):return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def crop_rgb(im,gray_key,box):
 local=im.crop(box)
 if has_alpha_data(im):
  rgba=visual_rgba(local,gray_key);v=Image.new('RGB',local.size,'white');v.paste(rgba,mask=rgba.getchannel('A'))
 else:v=local if local.mode=='RGB' else local.convert('RGB')
 return np.asarray(v)
def prov(result,box):
 result['coordinate_frame']='crop-local-decoded-image-pixel-edges';result['region']={'original_width':W,'original_height':H,'box_pixels':box};return result

def decode(im):
 assert im.size==(W,H) and im.format in ('PNG','JPEG');assert PC._header_reason(im,'rgb8',large_crop=W*H>4_000_000) is None
 key,_,scope=load_measured_source(im,coordinate_frame='native');assert scope is None and im.size==(W,H)
 return key

before=rss();start=time.perf_counter();export_bytes=[]
if mode=='fullarray':
 old=C._native_header_reason;C._native_header_reason=lambda im,**kw:old(im,max_pixels=9_000_000)
 try:
  if job=='palette':result=blindsight.measure_color_palette(src,crop=normalized[0])
  elif job=='region':result=blindsight.measure_color_regions(src,colors[0],crop=normalized[0])
  else:result=blindsight.measure_color_regions_batch(src,queries)
 finally:C._native_header_reason=old
elif mode=='roi':
 result_items=[]
 with Image.open(src) as im:
  key=decode(im)
  for box,k in zip(boxes,colors):
   a=crop_rgb(im,key,box);h,w=a.shape[:2]
   if job=='palette':
    base={'limit':16,'color_space':'decoded-rgb8','alpha_canvas':'#ffffff','coordinate_frame':'decoded-image-pixel-edges','exif_applied':False,'image_size':[w,h]};v={**base,'status':'measured',**P._inventory(a,16)}
   else:
    color,channels=C._options(k,0,1);v={**C._query_base(color,0,1),'image_size':[w,h],**C._measure(a,channels,0,1)}
   result_items.append(prov(v,box));del a
 result={'results':result_items} if job=='batch' else result_items[0]
elif mode in ('precompute','closed'):
 result_items=[];arrays={}
 with Image.open(src) as im:
  key=decode(im)
  for box in boxes:
   if tuple(box) not in arrays:arrays[tuple(box)]=crop_rgb(im,key,box)
  if mode=='closed':im.close()
 # Source decoded/validated and closed before computing exact color results.
 for box,k in zip(boxes,colors):
  a=arrays[tuple(box)];h,w=a.shape[:2]
  if job=='palette':
   base={'limit':16,'color_space':'decoded-rgb8','alpha_canvas':'#ffffff','coordinate_frame':'decoded-image-pixel-edges','exif_applied':False,'image_size':[w,h]};v={**base,'status':'measured',**P._inventory(a,16)}
  else:
   color,channels=C._options(k,0,1);v={**C._query_base(color,0,1),'image_size':[w,h],**C._measure(a,channels,0,1)}
  result_items.append(prov(v,box))
 result={'results':result_items} if job=='batch' else result_items[0]
else:
 # Strong direct developer recipe: one fully validated decode, copied/matted selected ROI, lossless export, existing API. Reuse duplicate ROI export.
 paths={};items=[]
 with tempfile.TemporaryDirectory(prefix='blindsight-direct-crop-') as d:
  with Image.open(src) as im:
   key=decode(im)
   for box in boxes:
    b=tuple(box)
    if b in paths:continue
    a=crop_rgb(im,key,box);p=Path(d)/f'crop{len(paths)}.png';Image.fromarray(a).save(p);export_bytes.append(p.stat().st_size);paths[b]=p;del a
   if mode=='manual-closed':im.close()
  if job=='batch' and len(paths)==1:
   b=boxes[0];v=blindsight.measure_color_regions_batch(paths[tuple(b)],[{'color':k} for k in colors]);result={'results':[prov(z,box) for z,box in zip(v['results'],boxes)]}
  else:
   for box,k in zip(boxes,colors):
    p=paths[tuple(box)];v=blindsight.measure_color_palette(p) if job=='palette' else blindsight.measure_color_regions(p,k);items.append(prov(v,box))
   result={'results':items} if job=='batch' else items[0]
elapsed=(time.perf_counter()-start)*1000;after=rss()
assert all(z['status']!='abstain' for z in result.get('results',[result])),result
if job=='palette':assert result['colors']==[{'color':'#000000','pixels':3000000},{'color':'#ffffff','pixels':1000000}] and result['distinct_colors']==2 and result['colors_complete']
else:
 a=result['results'][0] if job=='batch' else result
 assert a['status']=='component_cap' and a['matched_pixels']==a['components']==a['eligible_components']==1000000 and a['regions']==[] and not a['regions_complete']
 if job=='batch':
  b=result['results'][1];assert b['matched_pixels']==3000000 and b['components']==1 and b['regions'][0]['box_pixels']==[0,0,2000,2000] and b['regions_complete']

print(json.dumps({'id':c['id'],'kind':c['kind'],'job':job,'mode':mode,'before':before,'after':after,'wall_ms':elapsed,'result_sha':digest(result),'export_bytes':export_bytes,'region':boxes,'source_size':[W,H],'numpy':np.__version__,'version':blindsight.__version__}))
