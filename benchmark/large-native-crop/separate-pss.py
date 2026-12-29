"""Supplemental separate-install PSS observation; not causal explanation."""
from pathlib import Path
import sys,subprocess,json,random
P=Path(__file__).resolve().parent;old=Path(sys.argv[1]).absolute();new=Path(sys.argv[2]).absolute()
jobs=[(e,i) for e in (old,new) for i in range(3)];random.Random(4502).shuffle(jobs);out=[]
for exe,i in jobs:
 p={'case':'ordinary-separate-installed','a':'old-cap-a.png','b':'old-cap-b.png','size':[2000,1999],'repeat':i}
 r=json.loads(subprocess.check_output([str(exe),'-I',str(P/'installed-worker.py'),json.dumps(p)],text=True));out.append(r);print(r['version'],r['pre'],r['pre_pss'],r['post'],flush=True)
assert len({x['digest'] for x in out})==1
(P/'installed-separate-pss.json').write_text(json.dumps(out,indent=2)+'\n')
