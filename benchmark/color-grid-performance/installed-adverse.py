"""Repeat installed adverse timing cases, preserving balanced process order."""
import sys,subprocess,time,json,statistics,hashlib,random
from pathlib import Path
P=Path
if len(sys.argv)>1 and sys.argv[1]=='worker':
 import blindsight
 from blindsight import extractor
 path=sys.argv[2];mode=sys.argv[3];modules={'color':['colors'],'visual':['stats','colors','regions','structure','shapes']}[mode]
 metrics={};old=extractor._run_module;load=extractor.load_context
 def stage(m,ctx):
  t=time.perf_counter_ns();x=old(m,ctx);metrics[m.NAME]=(time.perf_counter_ns()-t)/1e6;return x
 def timed_load(*a,**k):
  t=time.perf_counter_ns();x=load(*a,**k);metrics['load_context']=(time.perf_counter_ns()-t)/1e6;return x
 extractor._run_module=stage;extractor.load_context=timed_load
 def call():
  metrics.clear();t=time.perf_counter_ns();d=blindsight.extract(path,modules=modules);wall=(time.perf_counter_ns()-t)/1e6;d.source='input'
  return {'wall_ms':wall,'stage_ms':dict(metrics),'json_sha256':hashlib.sha256(json.dumps(d.to_json(),sort_keys=True,separators=(',',':')).encode()).hexdigest(),'text_sha256':hashlib.sha256(d.to_text().encode()).hexdigest()}
 warm=call();vals=[call() for _ in range(4)]
 assert all((x['json_sha256'],x['text_sha256'])==(warm['json_sha256'],warm['text_sha256']) for x in vals)
 print(json.dumps({'version':blindsight.__version__,'rows':vals}))
else:
 paths={x['id']:x['path'] for x in json.loads(P('performance-next/manifest.json').read_text())}
 a,b=[P(s).absolute() for s in sys.argv[1:]];variants={'baseline':a,'candidate':b};r=random.Random(49126)
 plan=[('dither','visual'),('photo','color'),('thin','visual'),('thin','color'),('small','color'),('small','visual'),('random-large','visual')]
 rows=[]
 for case,mode in plan:
  orders=[['baseline','candidate'],['candidate','baseline']]*2;r.shuffle(orders)
  for i,order in enumerate(orders):
   got=[]
   for v in order:
    p=subprocess.run([str(variants[v]),'-I',__file__,'worker',paths[case],mode],check=True,capture_output=True,text=True)
    vals=json.loads(p.stdout);got.append(vals['rows'][0]);rows.extend({'case':case,'mode':mode,'pair':i,'order':order,'variant':v,'version':vals['version'],'repeat':j,**x} for j,x in enumerate(vals['rows']))
   assert (got[0]['json_sha256'],got[0]['text_sha256'])==(got[1]['json_sha256'],got[1]['text_sha256'])
  summary={}
  for v in variants:
   vals=[x for x in rows if x['case']==case and x['mode']==mode and x['variant']==v]
   summary[v]={'wall_median':statistics.median(x['wall_ms'] for x in vals),'wall_min':min(x['wall_ms'] for x in vals),'wall_max':max(x['wall_ms'] for x in vals),'stage_medians':{k:statistics.median(x['stage_ms'][k] for x in vals) for k in vals[0]['stage_ms']}}
  print(case,mode,summary,flush=True)
  P('performance-next/installed-adverse-results.json').write_text(json.dumps(rows,indent=2)+'\n')
