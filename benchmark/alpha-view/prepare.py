"""Frozen controls and independent integer white-matte references."""
import hashlib,json,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np
import cv2
root=Path(sys.argv[1]); originals=root/'originals'
out=root/'prepared';out.mkdir(exist_ok=True)
real=['mars','blank','fermi','leaflet-marker','leaflet-shadow','openmoji','cdc','cdc-doc','census-infographic','coffee','text','calculator0','calculator1','texteditor0','texteditor1','fontviewer0','fontviewer1']
items=[(n,originals/(n+'.png'),'authored-render' if n in ('cdc-doc','census-infographic') else 'native') for n in real]
def add(n,im,ext='png',**kw):
 p=out/(n+'.'+ext); im.save(p,**kw);items.append((n,p,'controlled'))
# Printed known text and real QR encoding, fully invisible or fully visible.
im=Image.new('RGBA',(640,400),'white'); d=ImageDraw.Draw(im)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',42)
d.text((20,20),'VISIBLE 2468',font=font,fill='black')
d.text((20,90),'HIDDEN 13579',font=font,fill='black')
q=cv2.QRCodeEncoder_create().encode('HIDDEN-ALPHA-13579')
q=Image.fromarray(q).resize((220,220),Image.Resampling.NEAREST).convert('RGBA')
im.paste(q,(20,160))
a=np.asarray(im).copy();a[80:,:,3]=0
add('control-hidden',Image.fromarray(a));add('control-visible',im)
rng=np.random.default_rng(67491)
a=rng.integers(0,256,(127,155,4),dtype=np.uint8);a[:,:,3]=np.resize(np.array([0,1,64,128,192,254,255],dtype=np.uint8),a.shape[:2])
add('control-partial',Image.fromarray(a));a[:,:,3]=255;add('control-opaque',Image.fromarray(a))
add('control-la',Image.fromarray(a[:,:,:2],'LA'))
p=Image.new('P',(80,80));p.putpalette([0,0,0,255,0,0,0,0,255]+[0]*759);p.putdata(np.resize([0,1,2],6400).tolist())
add('control-palette',p,transparency=bytes([0,125,255]))
p.putdata([2]*6400);add('control-unused-palette',p,transparency=0)
p=Image.new('RGB',(64,64),'red');ImageDraw.Draw(p).rectangle((0,0,31,31),fill='black');add('control-rgb-key',p,transparency=(0,0,0))
p=Image.new('L',(64,64),128);ImageDraw.Draw(p).rectangle((0,0,31,31),fill=0);add('control-l-key',p,transparency=0)
p=Image.new('RGBA',(64,64),(100,10,20,0));other=Image.new('RGBA',p.size,'red');add('control-apng',p,save_all=True,append_images=[other],duration=100,loop=0)
# Independent white matte computed numerically, not using the candidate or Pillow alpha_composite.
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows=[]
for n,p,kind in items:
 with Image.open(p) as im:
  q=np.asarray(im.convert('RGBA')).copy();alpha=q[:,:,3].astype('uint32');rgb=q[:,:,:3].astype('uint32')
  white=((rgb*alpha[:,:,None]+255*(255-alpha[:,:,None])+127)//255).astype('uint8')
  ref=out/(n+'-white.png');Image.fromarray(white).save(ref)
  mask=alpha==0; mutant=None
  if mask.any():
   q[mask,:3]=rng.integers(0,256,(int(mask.sum()),3),dtype='uint8')
   mutant=out/(n+'-mutant.png');Image.fromarray(q).save(mutant)
  rows.append(dict(id=n,kind=kind,source=str(p.relative_to(root)),source_sha256=hashfile(p),mode=im.mode,frames=getattr(im,'n_frames',1),size=list(im.size),alpha=[int(mask.sum()),int(((alpha>0)&(alpha<255)).sum()),int((alpha==255).sum())],reference=str(ref.relative_to(root)),reference_sha256=hashfile(ref),mutant=str(mutant.relative_to(root)) if mutant else None,mutant_sha256=hashfile(mutant) if mutant else None))
(root/'manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
