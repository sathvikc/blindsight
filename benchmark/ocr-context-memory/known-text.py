"""Actual locate_text / locate_text_batch end-to-end workload, independent freeze."""
from pathlib import Path
import inspect,hashlib,json,sys,time,resource,subprocess,statistics
import blindsight
from blindsight import context,extractor
P=Path(__file__).resolve().parent;root=P.parent
assert blindsight.__version__=='0.42.0'
def worker(v,id,path,queries,opts):
 src=inspect.getsource(context.load_context);start=src.index('    rgb_pil = visual if');end=src.index('    return ImageContext(',start)
 ns=dict(context.__dict__,_study_sentinel=None)
 exec(compile(src[:start]+'    rgb = gray = _study_sentinel\n\n'+src[end:],'<scratch-ocr-only>','exec'),ns)
 fn=context.load_context if v=='baseline' else ns['load_context'];timing=[]
 def stage(*a,**k):
  t=time.perf_counter_ns();r=fn(*a,**k);timing.append((time.perf_counter_ns()-t)/1e6);return r
 extractor.load_context=stage
 before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 t=time.perf_counter_ns();out=(blindsight.locate_text(path,queries[0],**opts) if len(queries)==1 else blindsight.locate_text_batch(path,queries,**opts))
 elapsed=(time.perf_counter_ns()-t)/1e6;peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 print(json.dumps({'id':id,'variant':v,'wall_ms':elapsed,'context_ms':sum(timing),'precall_hwm_kib':before,'parent_hwm_kib':peak,'child_hwm_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'digest':hashlib.sha256(json.dumps(out,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'loads':len(timing)}))
def run():
 base=json.loads((root/'text-batch-study/frozen.json').read_text())
 cases=[]
 for c in base[:3]:
  for mode in ('single','batch'):
   cases.append({'id':c['id']+'-'+mode,'path':c['relative_path'],'input_sha256':c['sha256'],'queries':c['queries'][:1] if mode=='single' else c['queries'],'options':{k:c[k] for k in ['match_limit','max_gap_ratio']}})
 (P/'known-text-freeze.json').write_text(json.dumps(cases,indent=2)+'\n')
 rows=[]
 for c in cases:
  assert hashlib.sha256((root/c['path']).read_bytes()).hexdigest()==c['input_sha256']
  for i,order in enumerate([['baseline','skip-working'],['skip-working','baseline'],['baseline','skip-working'],['skip-working','baseline']]):
   for v in order:
    r=subprocess.run([sys.executable,'-I',__file__,'worker',v,c['id'],str(root/c['path']),json.dumps(c['queries']),json.dumps(c['options'])],check=True,capture_output=True,text=True)
    rows.append({'pair':i,**json.loads(r.stdout)})
  vals=[x for x in rows if x['id']==c['id']]
  assert len({(x['digest'],x['loads']) for x in vals})==1
  print(c['id'],[(v,round(statistics.median(x['wall_ms'] for x in vals if x['variant']==v),2),round(statistics.median(x['context_ms'] for x in vals if x['variant']==v),2),round(statistics.median(x['parent_hwm_kib'] for x in vals if x['variant']==v)/1024,2)) for v in ('baseline','skip-working')],flush=True)
  (P/'known-text-results.json').write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':
 if sys.argv[1]=='worker':worker(*sys.argv[2:5],json.loads(sys.argv[5]),json.loads(sys.argv[6]))
 else:run()
