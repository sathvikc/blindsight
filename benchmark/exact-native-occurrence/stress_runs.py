import json,subprocess,sys,random
from pathlib import Path
import numpy as np
from PIL import Image
from compare import direct_cv,bounded_rows
from resource_probe import strict_load,hwm
from oracle import result
import time
cases=json.loads(Path('stress-freeze.json').read_text())
def main():
 if len(sys.argv)>1:
  c=next(c for c in cases if c['id']==sys.argv[1]);mode=sys.argv[2];pre=hwm();t=time.perf_counter();status,a=strict_load(c);assert status=='admitted';q,r=a
  if mode=='rows':z=bounded_rows(q,r)
  else:z={'status':'complete',**result(direct_cv(q,r),q.shape)}
  print(json.dumps(dict(id=c['id'],mode=mode,pre=pre,post=hwm(),ms=(time.perf_counter()-t)*1000,result=z)));return
 p=[(c['id'],m)for c in cases for m in ('rows','direct')for _ in range(3)];random.Random(456).shuffle(p);rows=[]
 for i,m in p:
  z=json.loads(subprocess.run([sys.executable,__file__,i,m],capture_output=True,text=True,check=True).stdout);rows.append(z);print(i,m,z['ms'],z['post']['VmHWM'],z['result'].get('count',z['result'].get('verified_lower_bound')),flush=True);Path('stress-runs.json').write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':main()
