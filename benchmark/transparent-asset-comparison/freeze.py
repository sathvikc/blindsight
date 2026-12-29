"""Freeze independent public transparent icon inputs, fixed canvases and actual pixel controls."""
import hashlib,json,subprocess,struct,zlib
from pathlib import Path
import numpy as np
from PIL import Image
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
sources={'heart.svg':{'url':'https://raw.githubusercontent.com/twbs/icons/v1.13.1/icons/heart.svg','sha256':'a05b737fb44a524cccf3ebdb6aef4f521a2d28741bf6c82c4d0525146e3341c0'},'heart-fill.svg':{'url':'https://raw.githubusercontent.com/twbs/icons/v1.13.1/icons/heart-fill.svg','sha256':'2903966b0b1a314d61485658ec700fea9ac4b996621fbbc08117da1f35896b69'},'rocket-color.png':{'url':'https://raw.githubusercontent.com/hfg-gmuend/openmoji/15.0.0/color/72x72/1F680.png','sha256':'a40c3872efce3589934d53bc3382066dae511d718c8899a210c896b76d7438c1'},'rocket-black.png':{'url':'https://raw.githubusercontent.com/hfg-gmuend/openmoji/15.0.0/black/72x72/1F680.png','sha256':'c6c1bd1e70419efcbbbf857777505864ccb9fc4796db97d78e5467582fd146a5'}}
for f,d in sources.items():assert sha(f)==d['sha256']
for icon in ('heart','heart-fill'):
 subprocess.run(['inkscape',icon+'.svg','-w','128','-b','white','-y','0','-o',icon+'.png'],capture_output=True,check=True)

def rgba(id):
 with Image.open(id+'.png') as im:return np.asarray(im.convert('RGBA')).copy()
controls=[]
for id in ('heart','rocket-color'):
 a=rgba(id);pixels=a[...,3];assert np.any(pixels==0) and np.any((pixels>0)&(pixels<255))
 b=a.copy();b[pixels==0,:3]^=255;hidden=id+'-hidden';Image.fromarray(b).save(hidden+'.png');controls.append(dict(id=hidden,base=id,operation='invert hidden RGB where alpha=0',pixel_count=int((pixels==0).sum())))
 y,x=np.argwhere((pixels>0)&(pixels<255))[0];b=a.copy();old=int(b[y,x,3]);new=(old+64)%256;b[y,x,3]=new;changed=id+'-alpha';Image.fromarray(b).save(changed+'.png');controls.append(dict(id=changed,base=id,operation='change only alpha of first row-major partial pixel by +64 modulo 256',pixel=[int(x),int(y)],before=list(map(int,a[y,x])),after=list(map(int,b[y,x]))))
files=[]
for id in ('heart','heart-fill','rocket-color','rocket-black',*(x['id'] for x in controls)):
 p=id+'.png';raw=Path(p).read_bytes()
 with Image.open(p) as im:mode=im.mode;size=list(im.size);info=list(im.info)
 files.append(dict(id=id,path=p,sha256=sha(p),raw_depth=raw[24],raw_color_type=raw[25],decoded_mode=mode,size=size,info_keys=info))
freeze={'protocol':'Independent published Bootstrap outline/fill heart and OpenMoji 15.0.0 colored/black rocket (actual variant pairs), two real source families. Fixed separate source-derived controls invert invisible RGB under alpha0 or change alpha by64 modulo256 at first row-major partial pixel, plus exact equal and different size. Decoded RGBA equality after valid 8-bit palette expansion is not encoded byte/palette-index equality; visible comparison uses separately chosen opaque white, black, and #102030 canvas and integer source-over, no implicit matte or color-profile transform. Freeze before comparing. Existing native opaque operator must abstain on nonopaque original and incompatible dimensions. Manual composite is a new raster with explicit caller policy, no source cap/ICC/high-depth bypass. Raw RGBA and each visible canvas compared independently.','sources':sources,'inkscape':subprocess.run(['inkscape','--version'],capture_output=True,text=True,check=True).stdout.strip(),'canvases':{'white':[255,255,255],'black':[0,0,0],'theme':[16,32,48]},'files':files,'controls':controls,'pairs':[['heart','heart'],['heart','heart-fill'],['heart','heart-hidden'],['heart','heart-alpha'],['rocket-color','rocket-color'],['rocket-color','rocket-black'],['rocket-color','rocket-color-hidden'],['rocket-color','rocket-color-alpha'],['heart','rocket-color']]}
Path('freeze.json').write_text(json.dumps(freeze,indent=2)+'\n');print('freeze',sha('freeze.json'));print(controls);print(files)
