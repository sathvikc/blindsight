from pathlib import Path
import json,time,subprocess,sys,random
from direct_compact import direct_compact
from resource_probe import strict_load,hwm
cases=json.loads(Path('corpus-freeze.json').read_text())['cases']+json.loads(Path('derived-freeze.json').read_text())+json.loads(Path('stress-freeze.json').read_text())
if len(sys.argv)>1:
 c=next(x for x in cases if x['id']==sys.argv[1]);pre=hwm();t=time.perf_counter();st,a=strict_load(c);assert st=='admitted';z=direct_compact(*a);print(json.dumps(dict(id=c['id'],pre=pre,post=hwm(),ms=(time.perf_counter()-t)*1000,result=z)));raise SystemExit
oracles=json.loads(Path('oracle-freeze.json').read_text());expect={x['id']:x for x in oracles};records=[];runs=[x['id'] for x in oracles]+['max8m-random','max8m-flat','max8m-common-row-negative']*3
random.Random(765).shuffle(runs)
for i in runs:
 z=json.loads(subprocess.run([sys.executable,__file__,i],capture_output=True,text=True,check=True).stdout);records.append(z)
 if i in expect:assert z['result']=={'count':expect[i]['count'],'boxes':expect[i]['preview_first128']},i
 else:
  ex=next(c['expected'] for c in cases if c['id']==i)
  if 'count'in ex:assert z['result']['count']==ex['count']
  else:assert z['result']=={'count':2,'boxes':ex['known_copies']}
 print(i,round(z['ms'],1),z['post']['VmHWM'],z['result']['count'],flush=True)
 Path('compact-runs.json').write_text(json.dumps(records,indent=2)+'\n')
