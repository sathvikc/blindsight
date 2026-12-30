"""Developer scans palette, then checks top-three observed literal RGB codes."""
from pathlib import Path
import sys,os,json,hashlib,time,tempfile
from PIL import Image
import numpy as np
T=os.environ['BLINDSIGHT_COLOR_TARGET'];sys.path.insert(0,T)
import blindsight
from blindsight import color_regions as C,color_palette as P,pixel_changes as PC
from blindsight.context import load_measured_source,has_alpha_data,visual_rgba
P0=Path(__file__).resolve().parent;root=P0.parent;q=next(c for c in json.loads((P0/'frozen-cases.json').read_text())['cases'] if c['id']==sys.argv[1]);mode=sys.argv[2];path=root/q['source'];box=q['box'];W,H=q['size'];x,y,X,Y=box;w,h=X-x,Y-y
assert Path(blindsight.__file__).resolve().is_relative_to(Path(T).resolve());assert hashlib.sha256(path.read_bytes()).hexdigest()==q['source_sha']
def rss():return {a.split(':')[0]:int(a.split()[1]) for a in Path('/proc/self/status').read_text().splitlines() if a.startswith(('VmHWM:','VmRSS:'))}
def roi():
 with Image.open(path) as im:
  assert PC._header_reason(im,'rgb8',large_crop=True) is None
  key,_,scope=load_measured_source(im,coordinate_frame='native');assert scope is None;local=im.crop(box);assert local.mode=='RGB' and not has_alpha_data(im);a=np.asarray(local);im.close();return a

def prov(r):r['region']={'original_width':W,'original_height':H,'box_pixels':box};r['coordinate_frame']='crop-local-decoded-image-pixel-edges';return r
before=rss();start=time.perf_counter();export=0
if mode=='manual':
 with tempfile.TemporaryDirectory(prefix='blindsight-color-workflow-') as d:
  temp=Path(d)/'roi.png';a=roi();Image.fromarray(a).save(temp);export=temp.stat().st_size;del a
  palette=prov(blindsight.measure_color_palette(temp));colors=[v['color'] for v in palette['colors'][:3]];batch={'results':[prov(v) for v in blindsight.measure_color_regions_batch(temp,[{'color':k} for k in colors])['results']]}
else:
 a=roi();palette=prov({'limit':16,'color_space':'decoded-rgb8','alpha_canvas':'#ffffff','coordinate_frame':'decoded-image-pixel-edges','exif_applied':False,'image_size':[w,h],'status':'measured',**P._inventory(a,16)});del a
 colors=[v['color'] for v in palette['colors'][:3]];a=roi();results=[]
 for k in colors:
  color,channels=C._options(k,0,1);results.append(prov({**C._query_base(color,0,1),'image_size':[w,h],**C._measure(a,channels,0,1)}))
 batch={'results':results}
elapsed=(time.perf_counter()-start)*1000;after=rss();digest=hashlib.sha256(json.dumps([palette,batch],sort_keys=True,separators=(',',':')).encode()).hexdigest();print(json.dumps({'id':q['id'],'mode':mode,'before':before,'after':after,'wall_ms':elapsed,'source_decodes':1 if mode=='manual' else 2,'export_bytes':export,'colors':colors,'result_sha':digest}))
