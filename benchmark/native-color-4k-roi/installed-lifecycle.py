"""Actual unmodified wheel, all valid larger synthetic sources, managed-close order."""
from pathlib import Path
import os,sys,json,hashlib
from PIL import Image,PngImagePlugin,JpegImagePlugin
T=os.environ['BLINDSIGHT_COLOR_TARGET'];sys.path.insert(0,T)
import blindsight
from blindsight import color_regions as C,color_palette as P
from PIL import ImageFile
ROOT=Path(__file__).resolve().parent.parent;here=ROOT/'color-roi4k-study';F=json.loads((here/'controls-freeze.json').read_text())['cases'];F=[c for c in F if not c.get('prior') and c.get('expect')=='eligible'];E=json.loads((here/'extra-freeze.json').read_text())['cases'];F += [{'id':c['source'],'source':str((here/'controls'/c['source']).relative_to(ROOT)),'sha':c['sha256'],'size':c['size'],'box':c['box']} for c in E if c['source']!='late-key.png'];assert blindsight.__version__=='0.47.0' and Path(blindsight.__file__).resolve().is_relative_to(Path(T).resolve());events=[];real_measure=C._measure;real_inventory=P._inventory;real_png_exit=PngImagePlugin.PngImageFile.__exit__;real_png_close=PngImagePlugin.PngImageFile.close;real_jpg_exit=JpegImagePlugin.JpegImageFile.__exit__;real_jpg_close=JpegImagePlugin.JpegImageFile.close
# Observe the actual native decoder methods, not a replacement source.
def wrap(real,k):
 def f(im,*a,**kw):
  if k=='exit':assert not any(z['kind']=='close' and z['id']==id(im) for z in events)
  events.append({'kind':k,'id':id(im),'size':list(im.size),'class':type(im).__name__});return real(im,*a,**kw)
 return f
PngImagePlugin.PngImageFile.__exit__=wrap(real_png_exit,'exit');PngImagePlugin.PngImageFile.close=wrap(real_png_close,'close');JpegImagePlugin.JpegImageFile.__exit__=wrap(real_jpg_exit,'exit');JpegImagePlugin.JpegImageFile.close=wrap(real_jpg_close,'close')
def require_closed(real):
 def f(*a,**kw):
  assert [z['kind'] for z in events]==['exit','close'],events
  events.append({'kind':'measure'})
  return real(*a,**kw)
 return f
# Batch runs several measurements; allow previous measured markers while requiring source release first.
def measured(real):
 def f(*a,**kw):
  assert [z['kind'] for z in events if z['kind']!='measure']==['exit','close'],events
  events.append({'kind':'measure'});return real(*a,**kw)
 return f
C._measure=measured(real_measure);P._inventory=measured(real_inventory);rows=[]
for c in F:
 path=ROOT/c['source'];assert hashlib.sha256(path.read_bytes()).hexdigest()==c['sha'];W,H=c['size'];x,y,X,Y=c['box'];box=[x/W,y/H,X/W,Y/H];events.clear();pal=blindsight.measure_color_palette(path,crop=box);assert pal['status']=='measured';p_ev=[z['kind'] for z in events];assert p_ev==['exit','close','measure'];col=pal['colors'][0]['color'];events.clear();r=blindsight.measure_color_regions(path,col,crop=box);r_ev=[z['kind'] for z in events];assert r_ev==['exit','close','measure'];assert r['matched_pixels']==pal['colors'][0]['pixels'];events.clear();b=blindsight.measure_color_regions_batch(path,[{'color':col,'crop':box},{'color':col,'crop':box}]);b_ev=[z['kind'] for z in events];assert b_ev==['exit','close','measure','measure'] and b['results']==[r,r];rows.append({'id':c['id'],'pillow':Image.__version__,'palette':pal,'region':r,'batch':b,'order':[p_ev,r_ev,b_ev]});print(c['id'],Image.__version__,'all 3 released source first',flush=True)
(here/('installed-lifecycle-'+sys.argv[1]+'.json')).write_text(json.dumps(rows,indent=2)+'\n');print('exact',len(rows))
