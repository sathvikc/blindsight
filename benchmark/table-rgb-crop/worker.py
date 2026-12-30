from pathlib import Path
import sys,json,hashlib,time,inspect,resource,os,gzip
from PIL import Image,PngImagePlugin,JpegImagePlugin
import blindsight
from blindsight.modules import tables
P=Path(__file__).resolve().parent; c=next(x for x in json.loads(gzip.decompress((P/'frozen-cases.json.gz').read_bytes()))['cases'] if x['id']==sys.argv[1]); mode=sys.argv[2]; p=P/'rasters'/(c['id']+'.png'); assert blindsight.__version__=='0.46.1'; assert tables.pytesseract is not None
assert hashlib.sha256(p.read_bytes()).hexdigest()==c['sha256']
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def rss():
 d={x.split(':',1)[0]:int(x.split()[1]) for x in Path('/proc/self/status').read_text().splitlines() if x.startswith(('VmRSS:','VmHWM:'))};return d
if mode=='direct':
 source=inspect.getsource(tables._cell_texts); assert source.count('ctx.visual_pil.convert("RGB").crop((')==1
 source=source.replace('ctx.visual_pil.convert("RGB").crop((', '(ctx.visual_pil if type(ctx.visual_pil) in (_PngImageFile,_JpegImageFile) and ctx.visual_pil.mode=="RGB" else ctx.visual_pil.convert("RGB")).crop((')
 tables._PngImageFile=PngImagePlugin.PngImageFile;tables._JpegImageFile=JpegImagePlugin.JpegImageFile;exec(source,tables.__dict__)
reads=[]; cells=[]; orig=tables._cell_texts; old=tables.pytesseract.image_to_data
state={'phase':'other'}
def rd(*a,**kw):
 x=a[0]; w={'phase':state['phase'],'shape':list(x.shape if hasattr(x,'shape') else x.size),'sha':hashlib.sha256(x.tobytes()).hexdigest(),'timeout':kw.get('timeout'),'config':kw.get('config'),'before':rss()}; reads.append(w);v=old(*a,**kw);w['result']=digest(v);return v
tables.pytesseract.image_to_data=rd
def cell(*args,**kw):
 ctx,bbox,ys,xs,w,h=args; cells.append({'box':list(bbox),'dimensions':list(ctx.visual_pil.size),'work':[w,h],'type':type(ctx.visual_pil).__name__,'mode':ctx.visual_pil.mode,'before':rss()});state['phase']='table'; t=time.perf_counter();
 try:return orig(*args,**kw)
 finally:cells[-1].update(after=rss(),ms=(time.perf_counter()-t)*1000);state['phase']='other'
tables._cell_texts=cell
mixed='mixed' in sys.argv[3:]; disable='no-text' in sys.argv[3:]; before=rss();start=time.perf_counter();d=blindsight.extract(p,modules=['tables','ocr'] if mixed else ['tables'],table_text=not disable); elapsed=(time.perf_counter()-start)*1000;after=rss(); data=d.get('tables').data; print(json.dumps({'id':c['id'],'mode':mode,'mixed':mixed,'disable':disable,'before':before,'after':after,'wall_ms':elapsed,'calls':cells,'reader':reads,'tables':data,'json':digest(d.to_json()),'text':hashlib.sha256(d.to_text().encode()).hexdigest()}))
