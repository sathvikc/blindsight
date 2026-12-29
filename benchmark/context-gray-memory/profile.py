"""In-memory exact context variant: replace only the existing luma expression."""
import numpy as np,cv2,json,inspect,hashlib,time,random,statistics,sys
from pathlib import Path
import blindsight
from blindsight import context,extractor,image_relation
P=Path;root=P.cwd().resolve()
def chunk(rgb,pixels):
 h,w=rgb.shape[:2];gray=np.empty((h,w),np.uint8);rows=max(1,pixels//w)
 for start in range(0,h,rows):
  gray[start:start+rows]=np.dot(rgb[start:start+rows,...,:3],[0.299,0.587,0.114]).astype(np.uint8)
 return gray
def variant(pixels):
 src=inspect.getsource(context.load_context)
 old='gray = np.dot(rgb[..., :3], [0.299, 0.587, 0.114]).astype(np.uint8)'
 assert src.count(old)==1
 ns=dict(context.__dict__,_study_gray=lambda rgb:chunk(rgb,pixels))
 exec(compile(src.replace(old,'gray = _study_gray(rgb)'),'<scratch-context-variant>','exec'),ns)
 return ns['load_context']
variants={'baseline':context.load_context,'row64k':variant(65536),'row128k':variant(131072),'row256k':variant(262144)}
def digest(a):return hashlib.sha256(a.tobytes()).hexdigest()
def measure(path,fn,mode):
 if mode=='context':
  t=time.perf_counter_ns();c=fn(path,composite_alpha=True);wall=(time.perf_counter_ns()-t)/1e6
  out={'rgb':digest(c.rgb),'gray':digest(c.gray),'shape':list(c.rgb.shape),'w':c.width,'h':c.height,'view':c.image_view,'frame':c.source_frame,'orientation':c.source_orientation}
  return {'wall_ms':wall,'digest':hashlib.sha256(json.dumps(out,sort_keys=True).encode()).hexdigest()}
 extractor.load_context=fn
 modules={'color':['colors'],'visual':['stats','colors','regions','structure','shapes']}[mode]
 t=time.perf_counter_ns();d=blindsight.extract(path,modules=modules);wall=(time.perf_counter_ns()-t)/1e6;d.source='input'
 return {'wall_ms':wall,'digest':hashlib.sha256(json.dumps(d.to_json(),sort_keys=True,separators=(',',':')).encode()).hexdigest(),'text_digest':hashlib.sha256(d.to_text().encode()).hexdigest()}
if __name__=='__main__':
 manifest=json.loads(P('performance-next/manifest.json').read_text());r=random.Random(91753)
 cases=[x for x in manifest if x['id'] in ('chart','cdc','gnome','alpha','bootstrap','pico','stacked','dither','photo','w9','random-large','odd','tiny','thin','small','solid')] if len(sys.argv)==1 else [x for x in manifest if x['id']==sys.argv[1]]
 rows=[]
 for case in cases:
  assert hashlib.sha256(P(case['path']).read_bytes()).hexdigest()==case['sha256']
  for mode in ('context','color','visual'):
   refs=measure(case['path'],variants['baseline'],mode)
   for v,fn in variants.items():
    a=measure(case['path'],fn,mode);assert a['digest']==refs['digest'] and a.get('text_digest')==refs.get('text_digest'),(case['id'],v,mode)
   for i in range(4):
    names=list(variants);r.shuffle(names)
    for v in names:
     a=measure(case['path'],variants[v],mode);assert a['digest']==refs['digest'] and a.get('text_digest')==refs.get('text_digest')
     rows.append({'id':case['id'],'mode':mode,'variant':v,'repeat':i,**a})
  print(case['id'],flush=True)
  P('gray-context-study/profile-results.json' if len(sys.argv)==1 else 'gray-context-study/'+sys.argv[1]+'-extra-results.json').write_text(json.dumps(rows,indent=2)+'\n')
 for mode in ('context','color','visual'):
  print(mode)
  for case in cases:
   m={v:statistics.median(x['wall_ms'] for x in rows if x['id']==case['id'] and x['mode']==mode and x['variant']==v) for v in variants}
   print(case['id'],{k:round(v,2) for k,v in m.items()})
