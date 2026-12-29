"""Compare public extraction in two separately installed release wheels."""
import sys,json,hashlib,random,statistics,time,subprocess,os
from pathlib import Path
P=Path
if len(sys.argv)>1 and sys.argv[1]=='worker':
 import blindsight
 path=sys.argv[2];mode=sys.argv[3];modules={'color':['colors'],'visual':['stats','colors','regions','structure','shapes']}[mode]
 def call():
  t=time.perf_counter_ns();d=blindsight.extract(path,modules=modules);wall=(time.perf_counter_ns()-t)/1e6;d.source='input'
  return {'wall_ms':wall,'json_sha256':hashlib.sha256(json.dumps(d.to_json(),sort_keys=True,separators=(',',':')).encode()).hexdigest(),'text_sha256':hashlib.sha256(d.to_text().encode()).hexdigest()}
 warm=call();vals=[call() for _ in range(3)]
 assert all((x['json_sha256'],x['text_sha256'])==(warm['json_sha256'],warm['text_sha256']) for x in vals)
 print(json.dumps({'version':blindsight.__version__,'rows':vals}))
else:
 old,new=[P(s).absolute() for s in sys.argv[1:]]
 variants={'baseline':old,'candidate':new};r=random.Random(76219);rows=[]
 manifest=json.loads(P('performance-next/manifest.json').read_text())
 for case in manifest:
  assert hashlib.sha256(P(case['path']).read_bytes()).hexdigest()==case['sha256']
  for mode in ('color','visual'):
   order=list(variants);r.shuffle(order);got=[]
   for v in order:
    p=subprocess.run([str(variants[v]),'-I',__file__,'worker',case['path'],mode],capture_output=True,text=True,check=True)
    vals=json.loads(p.stdout);got.append(vals['rows'][0]);rows.extend({'id':case['id'],'mode':mode,'variant':v,'version':vals['version'],'repeat':i,**x} for i,x in enumerate(vals['rows']))
   assert (got[0]['json_sha256'],got[0]['text_sha256'])==(got[1]['json_sha256'],got[1]['text_sha256'])
  print(case['id'],flush=True)
 P('gray-context-study/installed-pair-results.json').write_text(json.dumps(rows,indent=2)+'\n')
 for mode in ('color','visual'):
  print(mode)
  for case in manifest:
   a,b=[statistics.median(x['wall_ms'] for x in rows if x['id']==case['id'] and x['mode']==mode and x['variant']==v) for v in variants]
   print(case['id'],round(a,2),round(b,2),round(1-b/a,3))
