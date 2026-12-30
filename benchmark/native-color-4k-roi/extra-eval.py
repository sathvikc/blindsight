from pathlib import Path
import json,sys,os,hashlib
from PIL import Image
import numpy as np
T=os.environ['BLINDSIGHT_COLOR_TARGET'];sys.path.insert(0,T)
from blindsight.context import load_measured_source,has_alpha_data,visual_rgba
from blindsight import pixel_changes as PC
P=Path(__file__).resolve().parent;F=json.loads((P/'extra-freeze.json').read_text());R=P/'controls';rows=[]
for c in F['cases']:
 f=R/c['source'];assert hashlib.sha256(f.read_bytes()).hexdigest()==c['sha256'];x,y,X,Y=c['box'];r={'source':f.name,'decoder':Image.__version__,'sha':c['sha256']}
 try:
  with Image.open(f) as im:
   r['mode']=im.mode;r['depth_reason']=PC._header_reason(im,'rgb8',large_crop=True);assert r['depth_reason'] is None
   key,_,scope=load_measured_source(im,coordinate_frame='native');assert scope is None;r['key']=key;r['info_keys']=sorted(im.info)
   def matte(img):
    if has_alpha_data(im):
     rgba=visual_rgba(img,key);out=Image.new('RGB',img.size,'white');out.paste(rgba,mask=rgba.getchannel('A'));return np.asarray(out)
    return np.asarray(img.convert('RGB'))
   a=matte(im)[y:Y,x:X];b=matte(im.crop(c['box']));assert np.array_equal(a,b);r.update(status='eligible',roi_sha=hashlib.sha256(b.tobytes()).hexdigest(),row=b[0,:min(12,b.shape[1])].tolist());
   if f.name=='icc-rgb.png':
    with Image.open(R/'rgb.png') as untagged:assert np.array_equal(b,np.asarray(untagged.crop(c['box']).convert('RGB')))
 except Exception as e:r.update(status='error',type=type(e).__name__,reason=str(e));assert f.name=='late-key.png',r
 if f.name=='late-key.png':assert r['status']=='error',r
 rows.append(r);print(f.name,r['status'],r.get('roi_sha'),r.get('reason'),flush=True)
(P/('extra-results-'+sys.argv[1]+'.json')).write_text(json.dumps(rows,indent=2)+'\n')
