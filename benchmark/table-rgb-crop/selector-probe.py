import inspect,json,hashlib,sys
from pathlib import Path
from PIL import Image,ImageCms,JpegImagePlugin,PngImagePlugin
import blindsight
from blindsight.modules import tables
P=Path(__file__).resolve().parent; O=P/'selector-controls';O.mkdir(exist_ok=True);src=P/'rasters/bootstrap-standard.png'
base=Image.open(src).convert('RGB');base.thumbnail((1920,1080));exif=Image.Exif();exif[274]=6
for name,im,kw in [('native.jpg',base,{'quality':94,'dpi':(200,300)}),('oriented.jpg',base,{'quality':94,'exif':exif.tobytes()}),('profile.png',base,{'icc_profile':ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()}),('key.png',base,{'transparency':(255,255,255)}),('alpha.png',base.convert('RGBA'),{}),('gray.png',base.convert('L'),{}),('indexed.png',base.quantize(colors=32),{}),('cmyk.jpg',base.convert('CMYK'),{})]:
 if name=='alpha.png':im.putpixel((10,10),(255,0,0,0))
 im.save(O/name,**kw)
orig=tables._cell_texts;s=inspect.getsource(orig);needle='ctx.visual_pil.convert("RGB").crop(('; assert s.count(needle)==1;g=dict(tables.__dict__,_classes=(JpegImagePlugin.JpegImageFile,PngImagePlugin.PngImageFile));exec(s.replace(needle,'(ctx.visual_pil if type(ctx.visual_pil) in _classes and ctx.visual_pil.mode=="RGB" else ctx.visual_pil.convert("RGB")).crop(('),g);direct=g['_cell_texts']
plans=[('native',O/'native.jpg',{}),('orientation-native',O/'oriented.jpg',{}),('orientation-display',O/'oriented.jpg',{'coordinate_frame':'display'}),('profile-decoded',O/'profile.png',{}),('profile-icc',O/'profile.png',{'color_mode':'icc-srgb'}),('key',O/'key.png',{}),('alpha',O/'alpha.png',{}),('gray',O/'gray.png',{}),('indexed',O/'indexed.png',{}),('cmyk',O/'cmyk.jpg',{}),('crop',src,{'crop':(.3,.4,.71,.59)}),('low-res-crop',src,{'crop':(.3,.4,.31,.41)}),('invalid-crop',src,{'crop':(.3,.4,.29,.41)})]
H=lambda x:hashlib.sha256(x).hexdigest(); result=[]
for name,path,kw in plans:
 vals=[]
 for mode,fn in [('baseline',orig),('direct',direct)]:
  hits=[];read=[];old=tables.pytesseract.image_to_data
  def wrap(*args,**kwargs):
   ctx=args[0];im=ctx.visual_pil; before=H(im.tobytes());hits.append({'class':type(im).__name__,'mode':im.mode,'format':im.format,'info_keys':sorted(im.info),'size':im.size});v=fn(*args,**kwargs);assert H(im.tobytes())==before;return v
  def rd(x,*args,**kwargs):
   v=old(x,*args,**kwargs);read.append({'input':H(x.tobytes()),'shape':list(x.shape),'result':H(json.dumps(v,sort_keys=True).encode())});return v
  tables._cell_texts=wrap;tables.pytesseract.image_to_data=rd
  try:
   d=blindsight.extract(path,modules=['tables'],**kw);rec={'json':H(json.dumps(d.to_json(),sort_keys=True).encode()),'text':H(d.to_text().encode()),'geometry':d.get('tables').data,'hits':hits,'reader':read}
  except Exception as e:rec={'error':[type(e).__name__,str(e)],'hits':hits,'reader':read}
  finally:tables._cell_texts=orig;tables.pytesseract.image_to_data=old
  vals.append(rec)
 assert vals[0]==vals[1],(name,vals);result.append({'name':name,'input_sha':H(path.read_bytes()),'kwargs':kw,'proof':vals[0]});print(name,len(vals[0]['hits']),len(vals[0]['reader']),flush=True,file=sys.stderr)
(P/'selectors.json').write_text(json.dumps(result,indent=2)+'\n')
