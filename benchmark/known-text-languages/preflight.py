"""Bounded no-image engine initialization feasibility, not a shipped validator."""
from pathlib import Path
import os,json,sys,re,time,subprocess,statistics
from pytesseract.pytesseract import tesseract_cmd
P=Path(__file__).resolve().parent;root=P.parent
def options(value):
 if type(value) is not str or len(value)>65:raise ValueError('language must be one or two installed identifiers')
 parts=value.split('+')
 if not 1<=len(parts)<=2 or len(set(parts))!=len(parts) or any(not re.fullmatch(r'[a-z][a-z_]{0,31}',p) or p in {'osd','equ'} for p in parts):
  raise ValueError('language must contain one or two distinct flat lowercase text identifiers')
 return parts
def init(value,env):
 start=time.perf_counter()
 r=subprocess.run([tesseract_cmd,'--print-parameters','-l',value],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True,timeout=5)
 return {'language':value,'status':r.returncode,'stderr':r.stderr.strip().replace(str(root)+'/', ''),'ms':(time.perf_counter()-start)*1000}
def probe(value,env):
 parts=options(value);runs=[]
 for part in parts:
  r=init(part,env);runs.append(r)
  if r['status']!=0 or r['stderr']:return {'requested':value,'available':False,'commands':runs,'reason':'explicit language initialization could not be verified'}
 if len(parts)>1:
  r=init(value,env);runs.append(r)
  if r['status']!=0 or r['stderr']:return {'requested':value,'available':False,'commands':runs,'reason':'ordered language initialization could not be verified'}
 return {'requested':value,'available':True,'commands':runs}
valid_env=dict(os.environ,TESSDATA_PREFIX=str(P/'tessdata'),OMP_THREAD_LIMIT='1')
bad_env=dict(os.environ,TESSDATA_PREFIX=str(P/'bad-tessdata'),OMP_THREAD_LIMIT='1')
valid=[]
for l in ('eng','spa','hin','tel','ara','spa+eng','eng+spa','hin+eng','eng+hin','tel+eng','eng+tel','ara+eng','eng+ara'):
 trials=[probe(l,valid_env) for _ in range(3)]
 assert all(t['available'] for t in trials),(l,trials)
 valid.append({'language':l,'trials':trials,'median_preflight_ms':statistics.median(sum(x['ms'] for x in t['commands']) for t in trials)})
 print(l,round(valid[-1]['median_preflight_ms'],2),flush=True)
bad=[]
for l in ('missing','eng+missing','missing+eng','broken','eng+broken','broken+eng'):
 r=probe(l,bad_env);assert not r['available'];combined=init(l,bad_env)
 direct=subprocess.run([tesseract_cmd,str(P/'rasters/blank.png'),'stdout','-l',l],env=bad_env,capture_output=True,text=True,timeout=10)
 bad.append({'probe':r,'combined_initialization_without_guard':combined,'actual_ocr_status_without_guard':direct.returncode,'actual_ocr_stderr_without_guard':direct.stderr.strip().replace(str(root)+'/', '')})
 print(l,'guard rejects, raw OCR return',direct.returncode,flush=True)
invalid=[]
for value in ('','eng+','+eng','eng+eng','eng+hin+tel','ENG','../spa','script/Devanagari','--flag','eng spa','eng\n','osd','equ','a'*33,None):
 try:options(value)
 except ValueError:invalid.append(value)
 else:raise AssertionError(value)
(P/'preflight-results.json').write_text(json.dumps({'configured_executable':tesseract_cmd,'engine_commands_use_shell':False,'timeout_seconds':5,'valid':valid,'invalid_before_process':invalid,'bad':bad},indent=2,ensure_ascii=False)+'\n')
