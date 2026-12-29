"""Actual separately installed old/new public peak-process measurements."""
from pathlib import Path
import subprocess,sys,json,random,statistics,resource,tracemalloc,hashlib
P=Path
if len(sys.argv)>1 and sys.argv[1]=='worker':
 import blindsight
 from blindsight.context import load_context
 path=sys.argv[2];mode=sys.argv[3]
 before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;tracemalloc.start()
 if mode=='context':c=load_context(path,composite_alpha=True)
 else:d=blindsight.extract(path,modules=['colors'])
 _,peak=tracemalloc.get_traced_memory();tracemalloc.stop();after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 if mode=='context':digest=hashlib.sha256(c.gray.tobytes()+c.rgb.tobytes()).hexdigest()
 else:d.source='input';digest=hashlib.sha256(json.dumps(d.to_json(),sort_keys=True,separators=(',',':')).encode()).hexdigest()
 print(json.dumps({'version':blindsight.__version__,'before_peak_RSS_KiB':before,'after_peak_RSS_KiB':after,'tracemalloc_peak_bytes':peak,'digest':digest}))
else:
 old,new=[P(x).absolute() for x in sys.argv[1:]];envs={'baseline':old,'candidate':new};r=random.Random(221048)
 manifest=[x for x in json.loads(P('performance-next/manifest.json').read_text()) if x['id'] in ('cdc','w9','photo','bootstrap','pico','gnome','random-large','solid')]
 rows=[]
 for i in range(3):
  cases=[(v,c,m) for v in envs for c in manifest for m in ('context','color')];r.shuffle(cases)
  for v,c,m in cases:
   result=json.loads(subprocess.check_output([str(envs[v]),'-I',__file__,'worker',c['path'],m],text=True))
   rows.append({'id':c['id'],'mode':m,'variant':v,'repeat':i,**result})
  print('repeat',i,flush=True);P('gray-context-study/installed-memory-results.json').write_text(json.dumps(rows,indent=2)+'\n')
 for c in manifest:
  for m in ('context','color'):
   vals=[x for x in rows if x['id']==c['id'] and x['mode']==m]
   assert len({x['digest'] for x in vals})==1
   med={v:round(statistics.median(x['after_peak_RSS_KiB'] for x in vals if x['variant']==v)/1024,2) for v in envs}
   print(c['id'],m,med)
