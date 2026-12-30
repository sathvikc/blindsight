"""Actual installed new package boundary/ROI-array proof against frozen scratch oracle."""
from pathlib import Path
import os,sys,json,hashlib
from PIL import Image,ImageFile
import numpy as np
T=os.environ['BLINDSIGHT_COLOR_TARGET'];sys.path.insert(0,T)
import blindsight
from blindsight import color_regions as C
P=Path(__file__).resolve().parent;ROOT=P.parent;F=json.loads((P/'controls-freeze.json').read_text());prior={c['id']:c for c in F['cases']};E=json.loads((P/('controls-results-'+sys.argv[1]+'.json')).read_text());extras=json.loads((P/'extra-freeze.json').read_text())['cases'];extra_expected={x['source']:x for x in json.loads((P/('extra-results-'+sys.argv[1]+'.json')).read_text())};assert blindsight.__version__=='0.47.0' and Path(blindsight.__file__).resolve().is_relative_to(Path(T).resolve());events=[];arr=[];real_load=ImageFile.ImageFile.load;real_open=Image.open;real_roi=C._large_crop_rgb

def witness(im,*a,**kw):events.append({'kind':'load','size':list(im.size),'format':im.format});return real_load(im,*a,**kw)
def wopen(*a,**kw):events.append({'kind':'open'});return real_open(*a,**kw)
def wroi(im,box,*a):
 v=real_roi(im,box,*a);arr.append({'box':list(box),'hash':hashlib.sha256(v.tobytes()).hexdigest()});return v
ImageFile.ImageFile.load=witness;Image.open=wopen;C._large_crop_rgb=wroi
out=[]
def execute(id,path,crops,expected,expected_rois=None,lower=None):
 events.clear();arr.clear();old=Image.MAX_IMAGE_PIXELS
 if lower is not None:Image.MAX_IMAGE_PIXELS=lower
 try:
  try:
   if len(crops)==1:v=blindsight.measure_color_palette(path,crop=crops[0]);status=v.get('reason','eligible') if v['status']=='abstain' else 'eligible'
   else:
    q=[{'color':'#ffffff',**({'crop':k} if k is not None else {})} for k in crops];v=blindsight.measure_color_regions_batch(path,q);reasons=[x.get('reason') for x in v['results'] if x['status']=='abstain'];status=reasons[0] if reasons else 'eligible';assert not reasons or len(reasons)==len(q)
   result={'status':status,'response':v}
  except Exception as e:result={'status':'error','type':type(e).__name__,'message':str(e).replace(str(path),path.name)}
 finally:Image.MAX_IMAGE_PIXELS=old
 assert result['status']==('eligible' if expected=='old-path' else expected),(id,expected,result)
 loads=sum(e['kind']=='load' for e in events);opens=sum(e['kind']=='open' for e in events);result.update(id=id,expected=expected,events=events.copy(),arrays=arr.copy(),decoder_loads=loads,opens=opens)
 if expected not in ('eligible','old-path','error') or id in ('batch-over','rounded-empty','invalid-norm','invalid-norm-reversed','pillow-lower'):assert loads==0,(id,result)
 if id.startswith('invalid-norm'):assert opens==0
 if expected_rois is not None:
  assert arr==list({tuple(x['box']):{'box':x['box'],'hash':x['hash']} for x in expected_rois}.values()),(id,arr,expected_rois)
 if expected=='old-path':assert not arr
 out.append(result);print(id,result['status'],loads,len(arr),flush=True)
for e in E:
 id=e['id'];ref=prior.get(id,prior['exact9m-a.png']);path=ROOT/ref['source'];assert hashlib.sha256(path.read_bytes()).hexdigest()==ref['sha'];execute(id,path,e['crops'],e['status'],e.get('result') if e['status']=='eligible' else None,8_900_000 if id=='pillow-lower' else None)
for x in extras:
 path=P/'controls'/x['source'];assert hashlib.sha256(path.read_bytes()).hexdigest()==x['sha256'];W,H=x['size'];a,b,c,d=x['box'];r=extra_expected[x['source']];expected=[{'box':x['box'],'hash':r['roi_sha']}] if r['status']=='eligible' else None;execute(x['source'],path,[[a/W,b/H,c/W,d/H]],r['status'],expected)
(P/('installed-controls-'+sys.argv[1]+'.json')).write_text(json.dumps(out,indent=2)+'\n');print('exact',len(out))
