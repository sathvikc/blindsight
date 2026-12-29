"""Fresh process memory of actual context/selected extraction, digest after probe."""
import sys,json,tracemalloc,resource,hashlib,random,statistics,subprocess,runpy
from pathlib import Path
import numpy as np
import blindsight
from blindsight import extractor
P=Path
if len(sys.argv)>1:
 plan=runpy.run_path('gray-context-study/profile.py',run_name='gray_profile_module')
 v,path,mode=sys.argv[1:];fn=plan['variants'][v]
 before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 tracemalloc.start()
 if mode=='context':
  c=fn(path,composite_alpha=True)
 else:
  extractor.load_context=fn;d=blindsight.extract(path,modules=['colors'])
 current,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
 after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 if mode=='context':digest=hashlib.sha256(c.gray.tobytes()+c.rgb.tobytes()).hexdigest()
 else:d.source='input';digest=hashlib.sha256(json.dumps(d.to_json(),sort_keys=True,separators=(',',':')).encode()).hexdigest()
 print(json.dumps({'variant':v,'path':path,'mode':mode,'before_peak_RSS_KiB':before,'after_peak_RSS_KiB':after,'tracemalloc_peak_bytes':peak,'digest':digest}))
else:
 manifest=json.loads(P('performance-next/manifest.json').read_text())
 selected=[x for x in manifest if x['id'] in ('cdc','w9','photo','bootstrap','pico','gnome','solid','random-large')]
 variants=('baseline','row64k','row128k','row256k');r=random.Random(2472);rows=[]
 for i in range(3):
  tasks=[(x,v,m) for x in selected for v in variants for m in ('context','color')];r.shuffle(tasks)
  for case,v,m in tasks:
   out=subprocess.run([sys.executable,'-I',__file__,v,case['path'],m],check=True,capture_output=True,text=True)
   rows.append({'id':case['id'],'repeat':i,**json.loads(out.stdout)})
  print('repeat',i,flush=True)
  P('gray-context-study/memory-results.json').write_text(json.dumps(rows,indent=2)+'\n')
 for case in selected:
  for m in ('context','color'):
   vals=[x for x in rows if x['id']==case['id'] and x['mode']==m];assert len({x['digest'] for x in vals})==1
   summary={v:{'peak_RSS_KiB':statistics.median(x['after_peak_RSS_KiB'] for x in vals if x['variant']==v),'incremental_RSS_KiB':statistics.median(x['after_peak_RSS_KiB']-x['before_peak_RSS_KiB'] for x in vals if x['variant']==v),'trace_peak_B':statistics.median(x['tracemalloc_peak_bytes'] for x in vals if x['variant']==v)} for v in variants}
   print(case['id'],m,summary)
