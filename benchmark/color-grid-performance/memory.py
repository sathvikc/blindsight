import ast,cv2,numpy as np,sys,json,tracemalloc,resource,hashlib,os,subprocess,statistics,random
from pathlib import Path
from blindsight.modules import colors
import blindsight
# Pull only the two frozen experiment definitions, not another profile run.
tree=ast.parse(Path('performance-next/measure.py').read_text())
for node in tree.body:
 if isinstance(node,ast.FunctionDef) and node.name in ('numpy_packed','cv_hist'):exec(compile(ast.Module(body=[node],type_ignores=[]),'measure.py','exec'))
variants={'baseline':colors._cell_dominant,'numpy':numpy_packed,'opencv':cv_hist}
if len(sys.argv)>1:
 v,case,mode=sys.argv[1:]
 colors._cell_dominant=variants[v]
 if mode=='grid':
  rgb=np.random.default_rng(75401).integers(0,256,size=(1600,1600,3),dtype=np.uint8) if case=='random' else np.full((1600,1600,3),131,np.uint8)
  peak_before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;tracemalloc.start()
  result=colors._grid(rgb)
 else:
  peak_before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;tracemalloc.start()
  d=blindsight.extract(case,modules=['colors']);d.source='frozen';result=d.to_json()
 current,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
 print(json.dumps({'variant':v,'case':case,'mode':mode,'before_peak_rss_KiB':peak_before,'after_peak_rss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'tracemalloc_peak_bytes':peak,'digest':hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()}))
else:
 plan=[('random','grid'),('solid','grid'),('literal-text-study/rasters/fw9.png','extract'),('palette-study/rasters/bootstrap-solid.png','extract'),('palette-study/inputs/photo.jpg','extract'),('performance-next/solid.png','extract')]
 r=random.Random(1321);rows=[]
 for i in range(4):
  cases=[(v,c,m) for c,m in plan for v in variants];r.shuffle(cases)
  for v,c,m in cases:
   p=subprocess.run([sys.executable,'-I',__file__,v,c,m],check=True,capture_output=True,text=True);rows.append({'repeat':i,**json.loads(p.stdout)})
 for c,m in plan:
  vals=[x for x in rows if x['case']==c and x['mode']==m]
  assert len(set(x['digest'] for x in vals))==1
  print(c,m,{v:{field:round(statistics.median(x[field] for x in vals if x['variant']==v),1) for field in ('before_peak_rss_KiB','after_peak_rss_KiB','tracemalloc_peak_bytes')} for v in variants})
 Path('performance-next/memory.json').write_text(json.dumps(rows,indent=2)+'\n')
