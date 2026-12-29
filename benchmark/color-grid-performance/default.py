import ast,cv2,numpy as np,sys,json,hashlib,statistics,time,random
from pathlib import Path
from blindsight.modules import colors
from blindsight import extractor
import blindsight
for node in ast.parse(Path('performance-next/measure.py').read_text()).body:
 if isinstance(node,ast.FunctionDef) and node.name=='cv_hist':exec(compile(ast.Module(body=[node],type_ignores=[]),'measure.py','exec'))
original=colors._cell_dominant;variants={'baseline':original,'opencv':cv_hist};rows=[]
cases=[('chart','adoption-study/rasters/chart.png'),('gnome','adoption-study/rasters/ui-before.png'),('cdc','adoption-study/rasters/document.png'),('bootstrap','palette-study/rasters/bootstrap-solid.png'),('photo','palette-study/inputs/photo.jpg')]
stage={};old=extractor._run_module
def timed(module,ctx):
 t=time.perf_counter_ns();x=old(module,ctx);stage[module.NAME]=(time.perf_counter_ns()-t)/1e6;return x
extractor._run_module=timed
def call(fn,path):
 colors._cell_dominant=fn;stage.clear();t=time.perf_counter_ns();d=blindsight.extract(path);wall=(time.perf_counter_ns()-t)/1e6;d.source='input'
 return {'wall_ms':wall,'stage_ms':dict(stage),'json_sha256':hashlib.sha256(json.dumps(d.to_json(),sort_keys=True,separators=(',',':')).encode()).hexdigest(),'text_sha256':hashlib.sha256(d.to_text().encode()).hexdigest()}
r=random.Random(2041)
for case,path in cases:
 first=call(original,path)
 assert all(call(fn,path)['json_sha256']==first['json_sha256'] for fn in variants.values())
 for i in range(3):
  order=list(variants);r.shuffle(order)
  for v in order:
   result=call(variants[v],path);assert result['json_sha256']==first['json_sha256'] and result['text_sha256']==first['text_sha256']
   rows.append({'id':case,'variant':v,'repeat':i,**result})
 data={v:statistics.median(x['wall_ms'] for x in rows if x['id']==case and x['variant']==v) for v in variants};print(case,data,round(1-data['opencv']/data['baseline'],3),flush=True)
Path('performance-next/default-results.json').write_text(json.dumps({'deps':{'numpy':np.__version__,'opencv':cv2.__version__},'rows':rows},indent=2)+'\n')
