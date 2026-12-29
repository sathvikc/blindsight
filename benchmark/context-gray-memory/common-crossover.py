"""Exact wheel-installed target packages sharing one dependency environment."""
from pathlib import Path
import sys,json,subprocess,resource,tracemalloc,hashlib,random,statistics,time,os
P=Path
def proc_stats():
 s=P('/proc/self/status').read_text(); sm=P('/proc/self/smaps_rollup').read_text()
 def val(text,key):return int(next(x.split()[1] for x in text.splitlines() if x.startswith(key+':')))
 return {'rss_KiB':val(s,'VmRSS'),'hwm_KiB':val(s,'VmHWM'),'ru_maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'pss_anon_KiB':val(sm,'Pss_Anon'),'pss_file_KiB':val(sm,'Pss_File')}
if len(sys.argv)>1 and sys.argv[1]=='worker':
 target=P(sys.argv[2]).absolute();label,path,mode,kind=sys.argv[3:]
 sys.path.insert(0,str(target))
 import blindsight,numpy,cv2,PIL,importlib.metadata
 from blindsight import extractor
 from blindsight.context import load_context
 assert P(blindsight.__file__).is_relative_to(target),blindsight.__file__
 assert blindsight.__version__==importlib.metadata.version('blindsight')==('0.41.4' if label=='baseline' else '0.41.5')
 assert numpy.__version__=='2.5.5' and cv2.__version__=='4.14.0' and PIL.__version__=='13.0.0'
 # Both variants must use the exact same dependency paths and hashes.
 native_cv=P(cv2.__file__).parent/'cv2.abi3.so';native_np=next((P(numpy.__file__).parent/'_core').glob('_multiarray_umath*.so'))
 deps={'numpy_path':str(P(numpy.__file__).relative_to(P(sys.prefix))),'cv2_path':str(P(cv2.__file__).relative_to(P(sys.prefix)))}
 # Hashing whole libraries inflates peak; do not read them in memory workers.
 # Parent verifies exact hashes once. In worker only record common paths.
 if kind=='memory':
  before=proc_stats();tracemalloc.start()
  if mode=='context':c=load_context(path,composite_alpha=True)
  else:d=blindsight.extract(path,modules=['colors'])
  _,peak=tracemalloc.get_traced_memory();tracemalloc.stop();after=proc_stats()
  if mode=='context':digest=hashlib.sha256(c.gray.tobytes()+c.rgb.tobytes()).hexdigest()
  else:d.source='input';digest=hashlib.sha256(json.dumps(d.to_json(),sort_keys=True,separators=(',',':')).encode()).hexdigest()
  print(json.dumps({'version':blindsight.__version__,'deps':deps,'before':before,'after':after,'trace_peak_B':peak,'digest':digest}))
 else:
  selected={'color':['colors'],'visual':['stats','colors','regions','structure','shapes']}[mode];metrics={};old=extractor._run_module;load=extractor.load_context
  def stage(m,ctx):
   t=time.perf_counter_ns();x=old(m,ctx);metrics[m.NAME]=(time.perf_counter_ns()-t)/1e6;return x
  def timed_load(*a,**k):
   t=time.perf_counter_ns();x=load(*a,**k);metrics['load_context']=(time.perf_counter_ns()-t)/1e6;return x
  extractor._run_module=stage;extractor.load_context=timed_load
  def call():
   metrics.clear();t=time.perf_counter_ns();d=blindsight.extract(path,modules=selected);ms=(time.perf_counter_ns()-t)/1e6;d.source='input'
   return {'wall_ms':ms,'stage_ms':dict(metrics),'json_sha256':hashlib.sha256(json.dumps(d.to_json(),sort_keys=True,separators=(',',':')).encode()).hexdigest(),'text_sha256':hashlib.sha256(d.to_text().encode()).hexdigest()}
  warm=call();vals=[call() for _ in range(4)]
  assert all((x['json_sha256'],x['text_sha256'])==(warm['json_sha256'],warm['text_sha256']) for x in vals)
  print(json.dumps({'version':blindsight.__version__,'deps':deps,'rows':vals}))
else:
 interpreter=P(sys.argv[1]).absolute();targets={'baseline':P('gray-common/old').absolute(),'candidate':P('gray-common/new').absolute()};kind=sys.argv[2]
 paths={x['id']:x['path'] for x in json.loads(P('performance-next/manifest.json').read_text())}
 if kind=='memory':plan=[(i,m) for i in ('cdc','w9','photo','bootstrap','pico','random-large','solid') for m in ('context','color')]
 else:plan=[('w9','visual'),('random-large','visual'),('small','visual'),('tiny','visual'),('thin','visual'),('swatches','color'),('chart','color'),('gnome','color'),('photo','visual')]
 rows=[];r=random.Random(64728)
 for case,mode in plan:
  orders=[['baseline','candidate'],['candidate','baseline']]*2;r.shuffle(orders)
  for i,order in enumerate(orders):
   values=[]
   for v in order:
    raw=subprocess.check_output([str(interpreter),'-I',__file__,'worker',str(targets[v]),v,paths[case],mode,kind],text=True)
    result=json.loads(raw)
    if kind=='memory':rows.append({'id':case,'mode':mode,'variant':v,'pair':i,'order':order,**result});values.append(result['digest'])
    else:
     rows.extend({'id':case,'mode':mode,'variant':v,'pair':i,'order':order,'repeat':j,'version':result['version'],'deps':result['deps'],**row} for j,row in enumerate(result['rows']))
     values.append((result['rows'][0]['json_sha256'],result['rows'][0]['text_sha256']))
   assert values[0]==values[1],(case,mode)
  group=[x for x in rows if x['id']==case and x['mode']==mode]
  if kind=='memory':
   summary={v:{'before_HWM_MiB':statistics.median(x['before']['hwm_KiB'] for x in group if x['variant']==v)/1024,'before_RSS_MiB':statistics.median(x['before']['rss_KiB'] for x in group if x['variant']==v)/1024,'after_HWM_MiB':statistics.median(x['after']['hwm_KiB'] for x in group if x['variant']==v)/1024,'trace_peak_MiB':statistics.median(x['trace_peak_B'] for x in group if x['variant']==v)/1048576} for v in targets}
  else:
   summary={}
   for v in targets:
    z=[x for x in group if x['variant']==v];summary[v]={'median':statistics.median(x['wall_ms'] for x in z),'min':min(x['wall_ms'] for x in z),'max':max(x['wall_ms'] for x in z),'stage_medians':{k:statistics.median(x['stage_ms'][k] for x in z) for k in z[0]['stage_ms']}}
  print(case,mode,summary,flush=True)
  P(f'gray-context-study/common-{kind}-results.json').write_text(json.dumps(rows,indent=2)+'\n')
