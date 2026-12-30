"""Independent crop raster/metadata/ownership and controlled reader failure parity."""
import hashlib,json,sys,io,inspect,types
from pathlib import Path
import os
target=os.environ["BLINDSIGHT_TABLE_TARGET"];sys.path.insert(0,target)
from PIL import Image,ImageFile,PngImagePlugin,JpegImagePlugin,ImageCms
import numpy as np
import blindsight
from blindsight.modules import tables
P=Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest();classes=(JpegImagePlugin.JpegImageFile,PngImagePlugin.PngImageFile)
if tables.Output is None: tables.Output=types.SimpleNamespace(DICT="dict")
assert blindsight.__version__=='0.46.2' and Path(blindsight.__file__).resolve().is_relative_to(Path(target).resolve())
orig=tables._cell_texts; actual_crop=tables._rgb_crop
# Compare shipped table preparation to the former conversion, in one interpreter.
def direct(*args):
 return orig(*args)
def baseline(*args):
 tables._rgb_crop=lambda image,box:image.convert("RGB").crop(box)
 try:return orig(*args)
 finally:tables._rgb_crop=actual_crop
g=tables.__dict__
def info(im):return {k:{'type':type(v).__name__,'digest':H(v) if isinstance(v,bytes) else repr(v)} for k,v in im.info.items()}
def proof(im): return {'type':type(im).__name__,'mode':im.mode,'format':im.format,'filename':getattr(im,'filename',None),'size':im.size,'info':info(im),'bytes':H(im.tobytes())}
rows=[]
rng=np.random.default_rng(231)
for fmt,mode in [('PNG','RGB'),('JPEG','RGB'),('PNG','RGBA'),('PNG','L'),('PNG','LA'),('PNG','P'),('JPEG','CMYK')]:
 arr=rng.integers(0,256,(97,143,3),dtype=np.uint8);im=Image.fromarray(arr);im=im.convert(mode);stream=io.BytesIO();exif=Image.Exif();exif[274]=6;kw={'dpi':(150,300),'exif':exif.tobytes()};
 if mode=='RGB':kw['icc_profile']=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
 im.save(stream,fmt,**kw);stream.seek(0);a=Image.open(stream);a.load();
 for box in [(1,2,100,90),(0,0,143,97),(-1,-2,20,10),(2,2,2,2)]:
  left=a.convert('RGB').crop(box); right=actual_crop(a,box);assert proof(left)==proof(right),(fmt,mode,box,proof(left),proof(right)); original=proof(a)
  if right.width and right.height:right.putpixel((0,0),(1,2,3));assert proof(a)==original
  rows.append({'kind':'crop','format':fmt,'mode':mode,'box':box,'input':original,'output':proof(left),'stream_closed_before_explicit_close':stream.closed,'stream_position':None if stream.closed else stream.tell()})
 calls=[]
 class Reader:
  def image_to_data(self,x,**kw):
   calls.append({'sha':H(x.tobytes()),'size':list(x.shape),'kwargs':{k:str(v) for k,v in kw.items()}})
   if failure:raise RuntimeError('controlled reader error')
   return {'text':['hello','world'],'conf':[99,12],'left':[10,60],'top':[10,60],'width':[4,4],'height':[4,4]}
 reader=Reader();old=tables.pytesseract;tables.pytesseract=reader;g['pytesseract']=reader
 for failure in [False,True]:
  calls.clear();ctx=types.SimpleNamespace(visual_pil=a);args=(ctx,(1,2,100,90),[2,45,90],[1,50,100],143,97);before=proof(a);b=baseline(*args);c=direct(*args);assert b==c and calls[0]==calls[1] and proof(a)==before
  rows.append({'kind':'reader','format':fmt,'mode':mode,'failure':failure,'result':b,'receipt':calls[0]})
 tables.pytesseract=old
# exact subclass fallback: conversion hook visible and invoked in both plans; direct crop would bypass it.
class Custom(Image.Image):
 def convert(self,*a,**kw):
  result=super().convert(*a,**kw); result.putpixel((15,15),(1,2,3)); return result
im=Image.new('RGB',(100,100),'white');im.__class__=Custom; calls=[];reader=Reader();tables.pytesseract=reader;g['pytesseract']=reader;failure=False
ctx=types.SimpleNamespace(visual_pil=im);args=(ctx,(0,0,100,100),[0,50,100],[0,50,100],100,100);before=proof(im);b=baseline(*args);c=direct(*args);assert b==c and calls[0]==calls[1] and proof(im)==before;rows.append({'kind':'custom-fallback','receipt':calls[0],'result':b});tables.pytesseract=old
print(json.dumps({'blindsight':blindsight.__version__,'pillow':Image.__version__,'numpy':np.__version__,'controls':rows},indent=2))
