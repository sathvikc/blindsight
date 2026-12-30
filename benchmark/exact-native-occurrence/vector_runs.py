from pathlib import Path
import json,time,subprocess,sys,random
import numpy as np
from vector_bounded import vector_bounded
from resource_probe import strict_load,hwm
from oracle import scalar,result
cases=json.loads(Path('corpus-freeze.json').read_text())['cases']+json.loads(Path('derived-freeze.json').read_text())+json.loads(Path('stress-freeze.json').read_text())+json.loads(Path('supplemental-freeze.json').read_text())
if len(sys.argv)>1:
 c=next(x for x in cases if x['id']==sys.argv[1]);pre=hwm();t=time.perf_counter();st,a=strict_load(c)
 z=vector_bounded(*a)if st=='admitted' else {'status':'abstain','reason':st}
 print(json.dumps(dict(id=c['id'],pre=pre,post=hwm(),ms=(time.perf_counter()-t)*1000,result=z)));raise SystemExit
# Independent scalar for small inputs, comparison includes flat exact overlaps and random absence.
rng=np.random.default_rng(287);n=0
for i in range(1000):
 h,w=map(int,rng.integers(1,21,size=2));r=rng.integers(0,3,size=(h,w,3),dtype=np.uint8);qh,qw=map(int,rng.integers(1,12,size=2))
 if i%5==0:r[:]=i%3;q=np.full((qh,qw,3),i%3,np.uint8)
 elif qh<=h and qw<=w and i%2==0:q=r[:qh,:qw].copy()
 else:q=rng.integers(0,3,size=(qh,qw,3),dtype=np.uint8)
 a=result(scalar(q,r),q.shape);z=vector_bounded(q,r);assert z['status']=='complete' and z['count']==a['count'] and z['boxes']==a['preview_first128'],i;n+=1
print(n,'scalar vector matches')
oracles=json.loads(Path('oracle-freeze.json').read_text());expect={x['id']:x for x in oracles};records=[]
runs=[x['id']for x in oracles]+[x['id']for x in cases if x.get('scope')!='admitted' and x['id']not in expect and not x['id'].startswith('max8m')]+['max8m-random','max8m-flat','max8m-common-row-negative','anchor-collision-negative','max8m-periodic','max8m-opaque-rgba','max8m-nonopaque-corner']*3
random.Random(765).shuffle(runs)
for i in runs:
 z=json.loads(subprocess.run([sys.executable,__file__,i],capture_output=True,text=True,check=True).stdout);records.append(z);a=z['result']
 if i in expect:assert a['status']=='complete' and a['count']==expect[i]['count'] and a['boxes']==expect[i]['preview_first128'],i
 elif i=='anchor-collision-negative':assert a['status']=='incomplete' and a['verified_count_lower_bound']==0
 elif i=='max8m-periodic':assert a['status']=='incomplete' and a['verified_count_lower_bound']==8192 and len(a['boxes'])==128
 elif i=='max8m-nonopaque-corner':assert a=={'status':'abstain','reason':'nonopaque_image'}
 elif i.startswith('max8m'):
  ex=next(c['expected']for c in cases if c['id']==i)
  assert a['status']=='complete'
  if 'count'in ex:assert a['count']==ex['count']
  else:assert a['count']==2 and a['boxes']==ex['known_copies']
 else:assert a=={'status':'abstain','reason':next(c['scope']for c in cases if c['id']==i)}
 print(i,round(z['ms'],1),z['post']['VmHWM'],a['status'],a.get('count',a.get('verified_count_lower_bound')),flush=True)
 Path('vector-runs.json').write_text(json.dumps(records,indent=2)+'\n')
print('complete',len(records))
