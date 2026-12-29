from pathlib import Path
import sys,json,hashlib,time,random,statistics,platform,resource,os,traceback
import numpy as np,cv2
from PIL import Image
import blindsight
from blindsight import extractor
from blindsight.modules import colors
import importlib.metadata
P=Path;root=P.cwd().resolve();out=root/'performance-next';rng=np.random.default_rng(579013)
paths=[('chart','adoption-study/rasters/chart.png','real-chart'),('cdc','adoption-study/rasters/document.png','real-document'),('gnome','adoption-study/rasters/ui-before.png','real-ui'),('alpha','adoption-study/rasters/ui-alpha-before.png','real-ui-alpha'),('bootstrap','palette-study/rasters/bootstrap-solid.png','real-authored-css'),('pico','palette-study/rasters/pico-outline.png','real-authored-css'),('stacked','palette-study/rasters/stacked.png','real-chart'),('swatches','palette-study/rasters/swatches.png','real-swatches'),('dither','palette-study/rasters/dither.png','real-test-chart'),('photo','palette-study/inputs/photo.jpg','real-photo'),('w9','literal-text-study/rasters/fw9.png','real-document')]
for name,shape in [('random-large',(1600,1600,3)),('odd',(1501,1599,3)),('tiny',(1,2,3)),('thin',(1600,1,3)),('small',(31,47,3))]:
 p=out/f'{name}.png';a=rng.integers(0,256,size=shape,dtype=np.uint8);Image.fromarray(a).save(p);paths.append((name,str(p.relative_to(root)),'seeded-control'))
p=out/'solid.png';Image.new('RGB',(1600,1600),(253,127,31)).save(p);paths.append(('solid','performance-next/solid.png','seeded-control'))
manifest=[]
for label,path,kind in paths:
 with Image.open(path) as im:dims=im.size
 manifest.append({'id':label,'path':path,'kind':kind,'size':dims,'sha256':hashlib.sha256(P(path).read_bytes()).hexdigest()})
(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
orig=colors._cell_dominant
def numpy_packed(cell):
 # Bitwise packed 9-bit keys, exact bucket mapping, lower-sized arrays.
 r,g,b=np.moveaxis(cell,-1,0)
 keys=(r.astype(np.uint16)>>5)<<6
 keys|=(g.astype(np.uint16)>>5)<<3
 keys|=b>>5
 idx=int(np.bincount(keys.ravel(),minlength=512).argmax())
 selected=cell[keys==idx]
 return tuple(int(v) for v in selected.mean(axis=0))
def cv_hist(cell):
 # Exact integer hist bins on bounded uint8 working pixels; OpenCV float32
 # counts represent every possible <=1600^2 working pixel count exactly.
 h=cv2.calcHist([cell],[0,1,2],None,[8,8,8],[0,256]*3)
 top=int(h.argmax())
 count=int(h.ravel()[top])
 r,g,b=(top>>6)*32,((top>>3)&7)*32,(top&7)*32
 mask=cv2.inRange(cell,(r,g,b),(r+31,g+31,b+31))
 sums=cv2.sumElems(cv2.bitwise_and(cell,cell,mask=mask))
 return tuple(int(v)//count for v in sums[:3])
variants={'baseline':orig,'numpy':numpy_packed,'opencv':cv_hist}
# Independent exact controls scalar Counter + integer sum, including ties,
# all bucket boundaries, random noncontiguous/tiny/thin and equal colors.
from collections import Counter
case_rng=np.random.default_rng(789512)
for i in range(700):
 h=int(case_rng.integers(1,45));w=int(case_rng.integers(1,45));a=case_rng.integers(0,256,size=(h,w*2,3),dtype=np.uint8)[:,::2]
 if i%7==0:a[:]=[(i%8)*32,((i//8)%8)*32+31,255]
 if i%11==0:a=a[::-1,::-1]
 counts=Counter((int(r)>>5,int(g)>>5,int(b)>>5) for row in a for r,g,b in row)
 top=min(counts,key=lambda k:(-counts[k],k));points=[tuple(map(int,p)) for row in a for p in row if tuple(int(v)>>5 for v in p)==top];expected=tuple(sum(p[j] for p in points)//len(points) for j in range(3))
 for v,fn in variants.items():assert fn(a)==expected,(i,v,expected,fn(a))
# Deliberate equal-count bucket ties, including lower RGB bucket winner and
# exact-integer vs fractional averages with uint8 boundary colors.
for a in [np.array([[[0,31,32],[31,0,63],[32,0,0],[63,31,31]]],dtype=np.uint8),
          np.array([[[31,31,31],[32,32,32]]],dtype=np.uint8),
          np.array([[[0,255,31],[31,224,0],[15,240,15]]],dtype=np.uint8)]:
 for fn in variants.values():assert fn(a)==orig(a)
print('700 scalar oracle controls + three explicit ties pass',flush=True)
rows=[];randid=random.Random(478025)
selected={'color':['colors'],'visual':['stats','colors','regions','structure','shapes']}
stage={};ol=extractor.load_context;orun=extractor._run_module
def timed_load(*a,**k):
 t=time.perf_counter_ns();v=ol(*a,**k);stage['load_ms']=(time.perf_counter_ns()-t)/1e6;return v
def timed_run(m,ctx):
 t=time.perf_counter_ns();v=orun(m,ctx);stage[m.NAME]=(time.perf_counter_ns()-t)/1e6;return v
extractor.load_context=timed_load;extractor._run_module=timed_run
def call(path,modules,fn):
 colors._cell_dominant=fn;stage.clear();t=time.perf_counter_ns();val=blindsight.extract(path,modules=modules);ms=(time.perf_counter_ns()-t)/1e6
 val.source='frozen-input';j=val.to_json();txt=val.to_text()
 return {'wall_ms':ms,'stage_ms':dict(stage),'json_sha256':hashlib.sha256(json.dumps(j,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'text_sha256':hashlib.sha256(txt.encode()).hexdigest()}
for case in manifest:
 for mode,modules in selected.items():
  ref=call(case['path'],modules,orig)
  for fn in variants.values():
   p=call(case['path'],modules,fn);assert (p['json_sha256'],p['text_sha256'])==(ref['json_sha256'],ref['text_sha256'])
  for i in range(5):
   names=list(variants);randid.shuffle(names)
   for name in names:
    p=call(case['path'],modules,variants[name]);assert (p['json_sha256'],p['text_sha256'])==(ref['json_sha256'],ref['text_sha256']);rows.append({'id':case['id'],'mode':mode,'round':i,'variant':name,**p})
 print(case['id'],flush=True)
(out/'results.json').write_text(json.dumps({'version':blindsight.__version__,'python':sys.version,'platform':platform.platform(),'processor':platform.processor(),'numpy':np.__version__,'opencv':cv2.__version__,'cv_threads':cv2.getNumThreads(),'rows':rows},indent=2)+'\n')
for mode in selected:
 print('\n',mode)
 for case in manifest:
  data={n:statistics.median(x['wall_ms'] for x in rows if x['id']==case['id'] and x['mode']==mode and x['variant']==n) for n in variants}
  print(case['id'],{k:round(v,2) for k,v in data.items()},round(1-data['numpy']/data['baseline'],3),round(1-data['opencv']/data['baseline'],3))
