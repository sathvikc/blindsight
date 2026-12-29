"""Read-only feasibility: exact installed 0.42 context preparatory work omitted in OCR-only calls."""
from pathlib import Path
from PIL import Image
import inspect,hashlib,json,sys,time,resource,subprocess,random,statistics
import blindsight
from blindsight import context,extractor
from blindsight.modules import ocr
P=Path(__file__).resolve().parent;root=P.parent
assert blindsight.__version__=='0.42.0'
def freeze():
 cases=[
 ('gnome','adoption-study/rasters/ui-before.png',{}),
 ('cdc','adoption-study/rasters/document.png',{}),
 ('fda','perspective-study/fda-front.png',{}),
 ('va','perspective-study/va-front.png',{}),
 ('photo','palette-study/inputs/photo.jpg',{}),
 ('tiny','blindsight/examples/ocr-engine-order/staggered-columns.png',{}),
 ('display','blindsight/examples/display-coordinates/order-encoded.jpg',{'coordinate_frame':'display'}),
 ('later','blindsight/examples/animation-frames/status.gif',{'frame_index':2}),
 ('page','gray-context-study/two-pages.tif',{'page_index':1}),
 ('icc','blindsight/examples/icc-color/swapped.png',{'color_mode':'icc-srgb'}),
 ('alpha','adoption-study/rasters/ui-alpha-before.png',{}),
 ('crop','adoption-study/rasters/document.png',{'crop':[.1,.1,.8,.7]}),
 ]
 rows=[]
 for id,p,opts in cases:
  b=(root/p).read_bytes()
  with Image.open(root/p) as im:size=im.size
  rows.append({'id':id,'path':p,'options':opts,'input_sha256':hashlib.sha256(b).hexdigest(),'dimensions':size})
 (P/'frozen.json').write_text(json.dumps(rows,indent=2)+'\n')
def worker(v,id,path,opts):
 # The only local experimental difference is omitting the existing last
 # working-raster preparation. Sentinel arrays are deliberately unusable;
 # this is not a proposed public context API and does not alter installed files.
 src=inspect.getsource(context.load_context)
 start=src.index('    rgb_pil = visual if')
 end=src.index('    return ImageContext(',start)
 ns=dict(context.__dict__,_study_sentinel=None)
 exec(compile(src[:start]+'    rgb = gray = _study_sentinel\n\n'+src[end:],'<scratch-ocr-only>','exec'),ns)
 fn=context.load_context if v=='baseline' else ns['load_context']
 timing=[];calls=[];old=ocr._extract_words
 def stage(*a,**k):
  t=time.perf_counter_ns()
  r=fn(*a,**k)
  timing.append((time.perf_counter_ns()-t)/1e6)
  return r
 def engine(*a,**k):
  calls.append(1)
  return old(*a,**k)
 extractor.load_context=stage;ocr._extract_words=engine
 # After identical imports and compiling both alternatives, report Linux
 # parent high-water and child max RSS separately; not total memory.
 rss0=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 t=time.perf_counter_ns()
 d=blindsight.extract(path,modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order='engine',**opts)
 ms=(time.perf_counter_ns()-t)/1e6
 usage=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 child=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
 d.source='input'; j=d.to_json();dig=hashlib.sha256(json.dumps(j,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 data=d.results[0].data or {}; print(json.dumps({'id':id,'variant':v,'wall_ms':ms,'context_ms':sum(timing),'loads':len(timing),'engine_passes':len(calls),'precall_hwm_kib':rss0,'parent_hwm_kib':usage,'child_hwm_kib':child,'digest':dig,'text_digest':hashlib.sha256(d.to_text().encode()).hexdigest(),'pass':data.get('pass'),'word_count':data.get('word_count'),'available':d.results[0].available}))
def run():
 cases=json.loads((P/'frozen.json').read_text())
 rng=random.Random(29231);out=[]
 for c in cases:
  assert hashlib.sha256((root/c['path']).read_bytes()).hexdigest()==c['input_sha256']
  n=3 if c['id'] in {'gnome','cdc','fda','va','photo','tiny','crop'} else 1
  for i in range(n):
   variants=['baseline','skip-working'];rng.shuffle(variants)
   for v in variants:
    r=subprocess.run([sys.executable,'-I',__file__,'worker',v,c['id'],str(root/c['path']),json.dumps(c['options'])],check=True,capture_output=True,text=True)
    out.append({'pair':i,**json.loads(r.stdout)})
  vals=[x for x in out if x['id']==c['id']]
  assert len({(x['digest'],x['text_digest'],x['engine_passes'],x['loads']) for x in vals})==1,c['id']
  print(c['id'],[(v,round(statistics.median(x['wall_ms'] for x in vals if x['variant']==v),2),round(statistics.median(x['context_ms'] for x in vals if x['variant']==v),2),round(statistics.median(x['parent_hwm_kib'] for x in vals if x['variant']==v)/1024,2),vals[0]['pass'],vals[0]['engine_passes']) for v in ('baseline','skip-working')],flush=True)
  (P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':
 if sys.argv[1]=='freeze':freeze()
 elif sys.argv[1]=='worker':worker(*sys.argv[2:5],json.loads(sys.argv[5]))
 else:run()
