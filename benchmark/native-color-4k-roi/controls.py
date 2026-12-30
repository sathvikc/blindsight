from pathlib import Path
import sys,os,json,hashlib,math
from PIL import Image,ImageFile
import numpy as np
T=os.environ['BLINDSIGHT_COLOR_TARGET'];sys.path.insert(0,T)
from blindsight import color_regions as C,pixel_changes as PC
from blindsight.context import load_measured_source,has_alpha_data,visual_rgba
from blindsight.crop_extraction import validate_crop
P=Path(__file__).resolve().parent;ROOT=P.parent;F=json.loads((P/'controls-freeze.json').read_text());cases={x['id']:x for x in F['cases']};H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();load=ImageFile.ImageFile.load;open0=Image.open;events=[]
def witness(self,*a,**kw):
 events.append({'kind':'decoder_load','format':self.format,'size':list(self.size),'mode':self.mode});return load(self,*a,**kw)
def wopen(*a,**kw):
 events.append({'kind':'open'});return open0(*a,**kw)
ImageFile.ImageFile.load=witness;Image.open=wopen

def admission(path,crops):
 # Explicit new large-only feasibility: keep old fallback/refusal for mixed/no crop, no new setting.
 crops=[validate_crop(x) if x is not None else None for x in crops]
 if not path.exists():raise FileNotFoundError(path)
 if path.stat().st_size>32*1024*1024:return 'source_bytes_cap',None,None
 with Image.open(path) as im:
  W,H=im.size;size=[W,H];large=W*H>4_000_000 and all(x is not None for x in crops) and im.format in ('PNG','JPEG')
  if not large:
   reason=C._native_header_reason(im);return reason or 'old-path',None,None
  reason=PC._header_reason(im,'rgb8',large_crop=True)
  if reason:return reason,None,None
  boxes=[C._crop_box(c,W,H) for c in crops];
  if any(not(0<=x<X<=W and 0<=y<Y<=H) for x,y,X,Y in boxes):raise ValueError('crop box outside native source bounds')
  area=[(X-x)*(Y-y) for x,y,X,Y in boxes]
  if any(a>4_000_000 for a in area):return 'crop_cap',None,None
  if sum(area)>8_000_000:raise ValueError('batch exceeds 8000000 measured pixels')
  key,_,scope=load_measured_source(im,coordinate_frame='native');assert scope is None and im.size==(W,H)
  def matte(x):
   if has_alpha_data(im):
    rgba=visual_rgba(x,key);v=Image.new('RGB',x.size,'white');v.paste(rgba,mask=rgba.getchannel('A'));return v
   return x.convert('RGB')
  full=np.asarray(matte(im));results=[]
  for x,y,X,Y in boxes:
   roi=np.asarray(matte(im.crop((x,y,X,Y))));assert np.array_equal(roi,full[y:Y,x:X]),(im.mode,im.info.keys());results.append({'box':[x,y,X,Y],'hash':hashlib.sha256(roi.tobytes()).hexdigest(),'samples':roi[[0,-1],[0,-1]].tolist()})
  return 'eligible',size,results

def test(id,path,crops,expected,lower=None):
 events.clear();orig=Image.MAX_IMAGE_PIXELS
 if lower is not None:Image.MAX_IMAGE_PIXELS=lower
 try:
  try:status,size,result=admission(path,crops);r={'status':status,'size':size,'result':result}
  except Exception as e:r={'status':'error','type':type(e).__name__,'message':str(e).replace(str(path),path.name)}
 finally:Image.MAX_IMAGE_PIXELS=orig
 r['events']=events.copy();r['decoder_loads']=sum(e['kind']=='decoder_load' for e in events);r['opens']=sum(e['kind']=='open' for e in events);r.update(id=id,expected=expected,crops=crops)
 assert r['status']==expected,(id,r)
 if expected not in ('eligible','error','old-path'):assert r['decoder_loads']==0,(id,r)
 if expected=='eligible':assert r['decoder_loads']>0
 print(id,r['status'],'loads',r['decoder_loads'],flush=True);return r

out=[]
for q in F['cases']:
 p=ROOT/q['source'];# verify source bytes before admission instrumentation
 assert H(p)==q['sha']
 if not q.get('prior'):
  W,h=q['size'];x,y,X,Y=q['box'];c=[x/W,y/h,X/W,Y/h];out.append(test(q['id'],p,[c],q['expect']));continue
 n=q['id'];expected={'area-over.png':'input_cap','side-over.png':'input_cap','bytes-over.png':'source_bytes_cap','extra-rgb16-header.png':'unsupported_sample_depth','extra-gif.gif':'input_cap','extra-apng.png':'animated_image','truncated.png':'error','exact9m-a.png':'eligible','old-cap-a.png':'old-path'}[n];out.append(test(n,p,[[0,0,.1,.1]],expected))
p=ROOT/cases['exact9m-a.png']['source'];s=lambda x,y,X,Y:[x/4000,y/2250,X/4000,Y/2250]
for n,crops,expected,low in [('whole-crop-over',[[0,0,1,1]],'crop_cap',None),('exact-4m',[s(0,0,2000,2000)],'eligible',None),('crop-over',[s(0,0,2001,2000)],'crop_cap',None),('exact-batch-8m',[s(0,0,2000,2000),s(2000,250,4000,2250)],'eligible',None),('batch-over',[s(0,0,2000,2000),s(2000,250,4000,2250),s(0,0,1,1)],'error',None),('mixed-full',[s(0,0,10,10),None],'input_cap',None),('no-crop',[None],'input_cap',None),('rounded-empty',[[0,0,1e-8,1e-8]],'error',None),('invalid-norm',[[0,0,1.1,1]],'error',None),('invalid-norm-reversed',[[.6,.5,.4,.8]],'error',None),('pillow-lower',[s(0,0,10,10)],'error',8_900_000)]:
 r=test(n,p,crops,expected,low);out.append(r)
 if n in ('batch-over','rounded-empty','invalid-norm','invalid-norm-reversed','pillow-lower'):assert r['decoder_loads']==0,n
 if n.startswith('invalid-norm'):assert r['opens']==0,n
(P/'controls-results.json').write_text(json.dumps(out,indent=2)+'\n');print('total',len(out))
