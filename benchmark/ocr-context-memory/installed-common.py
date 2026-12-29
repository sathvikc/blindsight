"""Installed exact wheel targets, shared interpreter and identical dependencies."""
from pathlib import Path
import hashlib,json,sys,time,resource,subprocess,statistics
P=Path(__file__).resolve().parent;root=P.parent

def worker(target,expected,path,operation,query_json,opt_json):
 sys.path.insert(0,str(Path(target).resolve()))
 import blindsight
 from blindsight import extractor
 assert blindsight.__version__==expected and Path(blindsight.__file__).resolve().is_relative_to(Path(target).resolve())
 # Identical runtime dependency files selected by one shared interpreter.
 import cv2,numpy,PIL,pytesseract
 deps={m.__name__:m.__file__ for m in (cv2,numpy,PIL,pytesseract)}
 opts=json.loads(opt_json);queries=json.loads(query_json);timings=[]
 attr='load_context' if expected=='0.42.0' else '_load_ocr_context';f=getattr(extractor,attr)
 def stage(*a,**k):
  t=time.perf_counter_ns();out=f(*a,**k);timings.append((time.perf_counter_ns()-t)/1e6);return out
 setattr(extractor,attr,stage)
 before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 t=time.perf_counter_ns()
 if operation=='single':out=blindsight.locate_text(path,queries[0],**opts)
 elif operation=='batch':out=blindsight.locate_text_batch(path,queries,**opts)
 else:
  d=blindsight.extract(path,modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order='engine',**opts)
  out={'json':d.to_json(),'text':d.to_text()}
 elapsed=(time.perf_counter_ns()-t)/1e6;peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 print(json.dumps({'version':expected,'operation':operation,'wall_ms':elapsed,'load_ms':sum(timings),'loads':len(timings),'precall_hwm_kib':before,'parent_hwm_kib':peak,'child_hwm_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'digest':hashlib.sha256(json.dumps(out,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'dependency_paths':deps}))

def run(old,new):
 envs={'0.42.0':old,'0.42.1':new}
 cases=[]
 for c in json.loads((P/'known-text-freeze.json').read_text()):
  cases.append({**c,'operation':c['id'].split('-')[-1],'pairs':4})
 for c in json.loads((P/'frozen.json').read_text()):
  cases.append({**c,'id':'ocr-'+c['id'],'operation':'ocr','queries':[],'pairs':2})
 rows=[];dep_paths=None
 for c in cases:
  path=root/c['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==c['input_sha256']
  for i in range(c['pairs']):
   order=list(envs) if i%2==0 else list(reversed(envs))
   for version in order:
    r=subprocess.run([sys.executable,'-I',__file__,'worker',envs[version],version,str(path),c['operation'],json.dumps(c['queries']),json.dumps(c['options'])],check=True,capture_output=True,text=True)
    row=json.loads(r.stdout)
    if dep_paths is None:dep_paths=row['dependency_paths']
    assert row['dependency_paths']==dep_paths
    del row['dependency_paths'];rows.append({'id':c['id'],'pair':i,**row})
  vals=[x for x in rows if x['id']==c['id']]
  assert len({(x['digest'],x['loads']) for x in vals})==1,c['id']
  print(c['id'],[(v,round(statistics.median(x['wall_ms'] for x in vals if x['version']==v),2),round(statistics.median(x['load_ms'] for x in vals if x['version']==v),2),round(statistics.median(x['parent_hwm_kib'] for x in vals if x['version']==v)/1024,2)) for v in envs],flush=True)
  (P/'installed-common-results.json').write_text(json.dumps({'identical_dependency_file_paths':True,'rows':rows},indent=2)+'\n')
if __name__=='__main__':
 if sys.argv[1]=='worker':worker(*sys.argv[2:])
 else:run(*sys.argv[2:])
