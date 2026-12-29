"""Single bounded requested-combination initialization vs separate + combination."""
from pathlib import Path
import json,os,statistics,subprocess,sys,time

from pytesseract.pytesseract import tesseract_cmd
P=Path(__file__).resolve().parent;root=P.parent
def init(value,env):
 start=time.perf_counter()
 r=subprocess.run([tesseract_cmd,'--print-parameters','-l',value],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True,timeout=5)
 return {'language':value,'available':r.returncode==0 and not r.stderr.strip(),'status':r.returncode,'stderr':r.stderr.strip().replace(str(root)+'/', ''),'ms':(time.perf_counter()-start)*1000}
def separate(value,env):
 parts=value.split('+');out=[]
 for x in parts:
  r=init(x,env);out.append(r)
  if not r['available']:return out
 if len(parts)>1:out.append(init(value,env))
 return out
env=dict(os.environ,TESSDATA_PREFIX=str(P/'tessdata'),OMP_THREAD_LIMIT='1')
bad_env=dict(os.environ,TESSDATA_PREFIX=str(P/'bad-tessdata'),OMP_THREAD_LIMIT='1')
valid=[]
for l in ('eng','spa','hin','tel','ara','spa+eng','eng+spa','hin+eng','eng+hin','tel+eng','eng+tel','ara+eng','eng+ara'):
 rows=[]
 for i,order in enumerate([['combined','separate'],['separate','combined'],['combined','separate'],['separate','combined']]):
  for mode in order:
   r=[init(l,env)] if mode=='combined' else separate(l,env)
   assert all(x['available'] for x in r)
   rows.append({'pair':i,'mode':mode,'runs':r,'total_ms':sum(x['ms'] for x in r)})
 med={m:statistics.median(x['total_ms'] for x in rows if x['mode']==m) for m in ('combined','separate')}
 print(l,med,flush=True);valid.append({'language':l,'medians':med,'rows':rows})
bad=[]
for l in ('missing','eng+missing','missing+eng','broken','eng+broken','broken+eng'):
 combined=init(l,bad_env);sep=separate(l,bad_env);assert not combined['available'] and not all(r['available'] for r in sep)
 bad.append({'language':l,'combined':combined,'separate':sep})
(P/'combined-probe-results.json').write_text(json.dumps({'valid':valid,'bad':bad,'success_warning_policy':'Any stderr, including synthetic harmless warning, means exact initialization not verified; report unavailable instead of claiming missing language or silently accepting.'},indent=2)+'\n')
