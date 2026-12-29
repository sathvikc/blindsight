"""Actual plugin discovery, caller stream/owned Pillow lifetime, and custom decoder boundary."""
import inspect,sys,json,hashlib,io
from pathlib import Path
import numpy as np
from PIL import Image,ImageFile,JpegImagePlugin,PngImagePlugin
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'plugin-fixture'))
import os
target=os.environ.get("BLINDSIGHT_RGB_TARGET")
if target:sys.path.insert(0,target)
import blindsight
from blindsight import context
assert blindsight.__version__==sys.argv[1];variant=sys.argv[1];original=context._load_context;source=inspect.getsource(original);needle='    rgb_pil = visual if visual is not None else pil_original.convert("RGB")\n';hits=[]
sha=lambda a:hashlib.sha256(a).hexdigest()
def proof(ctx):
 return dict(rgb=sha(ctx.rgb.tobytes()),gray=sha(ctx.gray.tobytes()),visual=sha(ctx.visual_pil.tobytes()),pil_mode=ctx.pil.mode,pil_format=ctx.pil.format,pil_class=type(ctx.pil).__name__,filename_basename=Path(getattr(ctx.pil,"filename","")).name,pil_metadata_sha256=sha(json.dumps(ctx.pil.info,sort_keys=True,default=str).encode()),pil_exif_sha256=sha(json.dumps(dict(ctx.pil.getexif()),sort_keys=True,default=str).encode()),visual_same_pil=ctx.visual_pil is ctx.pil,fp_detached=getattr(ctx.pil,'fp',None) is None,rgb_readonly=not ctx.rgb.flags.writeable,rgb_base=type(ctx.rgb.base).__name__)
out=[];copies=[];copy=Image.Image.copy
def wcopy(self,*a,**kw):
 copies.append([type(self).__name__,list(self.size),self.mode]);return copy(self,*a,**kw)
Image.Image.copy=wcopy
for file in (P/'inputs/arboretum.jpg',P/'rasters/rgb-small.png',P/'rasters/rgb-large-png.png'):
 copies.clear();hits.clear();c=context.load_context(str(file),composite_alpha=True);rec={'case':file.name,'owned':proof(c),'copy_calls':copies.copy(),'reuse_hits':hits.copy()}
 # Existing direct load_context(path-like) accepts a caller-owned byte stream.
 stream=io.BytesIO(file.read_bytes());copies.clear();hits.clear();cs=context.load_context(stream,composite_alpha=True);rec['caller_stream']=proof(cs);rec.update(stream_closed=stream.closed,stream_position=stream.tell(),stream_reuse_hits=hits.copy(),stream_copy_calls=copies.copy());assert not stream.closed
 old_stream_array=(sha(cs.rgb.tobytes()),sha(cs.gray.tobytes()));cs.pil.close();rec['stream_closed_after_explicit_pil_close']=stream.closed;rec['stream_array_after_close']=(sha(cs.rgb.tobytes()),sha(cs.gray.tobytes()))==old_stream_array;assert rec['stream_array_after_close']
 # With a concrete owned source the already returned snapshot remains valid after PIL close.
 old=(sha(c.rgb.tobytes()),sha(c.gray.tobytes()));c.pil.close();rec['array_after_source_close']=(sha(c.rgb.tobytes()),sha(c.gray.tobytes()))==old;assert rec['array_after_source_close']
 # This is an actual discovered entry point loaded via public extraction.
 d=blindsight.extract(str(file),modules=['stats','rgb_owned_probe'],enable_plugins=True);rec['plugin']=d.get('rgb_owned_probe').data;assert d.get('rgb_owned_probe').available;assert all(rec['plugin'][k] for k in ('visual_same_pil','mutation_visible_in_pil','rgb_unchanged','gray_unchanged','gray_mutation_independent','rgb_readonly','gray_writeable','fp_closed_or_detached'))
 out.append(rec)
# A custom decoder overriding conversion must stay on the old path. This synthetic file's first pixel has an observable conversion side effect.
class ProbeImage(ImageFile.ImageFile):
 format='RGBPROBE';format_description='Lifecycle probe only'
 def _open(self):
  if self.fp.read(5)!=b'PROBE':raise SyntaxError('probe signature')
  self._mode='RGB';self._size=(2,2);self.tile=[ImageFile._Tile('raw',(0,0,2,2),5,('RGB',0,1))]
 def convert(self,mode=None,*a,**kw):
  result=super().convert(mode,*a,**kw);result.putpixel((0,0),(0,255,0));return result
Image.register_open('RGBPROBE',ProbeImage,lambda b:b.startswith(b'PROBE'))
custom=P/'rasters/custom-rgb.probe';custom.write_bytes(b'PROBE'+bytes([255,0,0]*4));hits.clear();copies.clear();c=context.load_context(str(custom),composite_alpha=True);assert c.rgb[0,0].tolist()==[0,255,0];out.append({'case':'custom-class','proof':proof(c),'first_working_pixel':c.rgb[0,0].tolist(),'reuse_hits':hits.copy(),'copy_calls':copies.copy()})
# Caller PIL images aren't public extraction inputs; preserve ordinary TypeError.
try:blindsight.extract(Image.new('RGB',(10,10)))
except TypeError:out.append({'case':'caller-pil-object','error':'TypeError'})
else:raise AssertionError('unexpected caller PIL admission')
print(json.dumps(out,indent=2))
