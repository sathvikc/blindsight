"""Matched interpreter/dependencies, separate installed wheel targets; absolute HWM."""
from pathlib import Path
import json,subprocess,sys,os,random,statistics,hashlib
P=Path(__file__).resolve().parent;exe=Path(sys.argv[1]).absolute();A=P/'common-targets'
def run(target,p):
 env=dict(os.environ,BLINDSIGHT_BENCH_TARGET=str(A/target));return json.loads(subprocess.check_output([str(exe),'-I',str(P/'installed-worker.py'),json.dumps(p)],text=True,env=env))
raw=json.loads((P/'installed-resource-results.json').read_text());plans=[];seen=set()
for r in raw:
 p=r['plan'];case=p['case'];box=tuple(p.get('crop') or [])
 if case=='old-nearcap-full':
  if case in seen:continue
  seen.add(case)
  for target in ('old','new'):
   for repeat in range(5):plans.append((target,{**p,'repeat':repeat,'case':'ordinary-cap-matched'},r))
 elif case.endswith('-4k-roi') or (case in ('gray-alpha','large-rgb-big','large-rgba-big') and box==(0,0,2000,2000)):
  if (case,box) in seen:continue
  seen.add((case,box))
  for repeat in range(3):plans.append(('new',{**p,'repeat':repeat},r))
random.Random(4501).shuffle(plans);out=[]
for target,p,reference in plans:
 r=run(target,p);v=r['result'];assert v==reference['result'],(target,p,v,reference['result']);out.append(r);print(target,p['case'],p['repeat'],r['pre']['VmHWM']/1024,r['post']['VmHWM']/1024,flush=True)
(P/'installed-common-results.json').write_text(json.dumps(out,indent=2)+'\n')
# Verify dependency module origins and file hashes same on identical interpreter.
code='''import sys,os,hashlib,json,pathlib
sys.path.insert(0,os.environ["BLINDSIGHT_BENCH_TARGET"])
import blindsight,cv2,PIL,numpy
a=pathlib.Path(blindsight.__file__).resolve();assert a.is_relative_to(pathlib.Path(os.environ["BLINDSIGHT_BENCH_TARGET"]).resolve());print(json.dumps({"version":blindsight.__version__,"package_hash":hashlib.sha256(a.read_bytes()).hexdigest(),"deps":{m.__name__:{"version":m.__version__,"sha256":hashlib.sha256(pathlib.Path(m.__file__).read_bytes()).hexdigest()} for m in (cv2,PIL,numpy)} }))'''
receipts=[]
for target in ('old','new'):
 receipts.append(json.loads(subprocess.check_output([str(exe),'-I','-c',code],text=True,env=dict(os.environ,BLINDSIGHT_BENCH_TARGET=str(A/target)))))
assert receipts[0]['version']=='0.44.0' and receipts[1]['version']=='0.45.0' and receipts[0]['deps']==receipts[1]['deps']
(P/'installed-common-dependencies.json').write_text(json.dumps(receipts,indent=2)+'\n')
