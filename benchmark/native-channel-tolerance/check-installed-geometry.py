"""Independent SciPy geometry and actual installed payload digest verification."""
from pathlib import Path
import json,hashlib
from PIL import Image
import numpy as np
from scipy import ndimage
P=Path(__file__).resolve().parent;O=P/'rasters'
raw=json.loads((P/'results.json').read_text());crops=json.loads((P/'roi-results.json').read_text());actual=json.loads((P/'installed-results.json').read_text());actual_crops=json.loads((P/'installed-crop-results.json').read_text())
def key(r):return r['source'],r['edit'],r['condition']
def sha(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def delta(src):
 a=np.asarray(Image.open(O/src['first']).convert('RGB'));b=np.asarray(Image.open(O/src['second']).convert('RGB'));return np.abs(a.astype(np.int16)-b.astype(np.int16)).max(axis=2)
def expected(baseline,d,t):
 v=dict(baseline);v['channel_tolerance']=t
 if t==0:return v
 mask=d>t;h,w=d.shape;labels,n=ndimage.label(mask,np.ones((3,3),dtype=np.uint8));count=int(mask.sum());v.update(method='same_coordinate_decoded_rgb8_threshold',changed_pixels=count,changed_fraction=count/(w*h),components=n,regions_complete=n<=128,regions=[],status='compared' if n<=128 else 'component_cap')
 if n>128:v['reason']='too_many_components';return v
 v.pop('reason',None)
 counts=np.bincount(labels.ravel())[1:]
 for (yy,xx),c in zip(ndimage.find_objects(labels),counts):
  box=[xx.start,yy.start,xx.stop,yy.stop];v['regions'].append({'box_pixels':box,'pixels':int(c),'bbox':[box[0]/w,box[1]/h,box[2]/w,box[3]/h]})
 v['regions'].sort(key=lambda r:(r['box_pixels'][1],r['box_pixels'][0],r['box_pixels'][3],r['box_pixels'][2],r['pixels']))
 return v
rmap={key(x):x for x in raw};amap={key(x):x for x in actual};cmap={key(x):x for x in actual_crops};checks=[]
for r in raw:
 t=254;v=expected(r['native_exact'],delta(r),t);got=next(x for x in amap[key(r)]['results'] if x['tolerance']==t);assert sha(v)==got['sha256'];checks.append({'source':r['source'],'edit':r['edit'],'condition':r['condition'],'threshold':t,'payload_sha256':sha(v)})
for r in crops:
 x0,y0,x1,y1=r['crop'];d=delta(rmap[key(r)])[y0:y1,x0:x1]
 for z in cmap[key(r)]['results']:
  t=z['threshold'];v=expected(r['exact_crop'],d,t);assert sha(v)==z['sha256'],(key(r),t);checks.append({'source':r['source'],'edit':r['edit'],'condition':r['condition'],'threshold':t,'crop':r['crop'],'payload_sha256':sha(v)})
(P/'installed-geometry-checks.json').write_text(json.dumps(checks,indent=2)+'\n');print('extra/full geometry and ROI digest exact:',len(checks))
