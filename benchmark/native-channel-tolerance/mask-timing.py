from pathlib import Path
import json,subprocess,sys,random,statistics
p=Path(__file__).resolve().parent;rows=[]
plans=[(case,method,repeat) for case in ('screenshot','roi','near-cap','solid-cap') for repeat in range(5) for method in ('opencv','numpy','pillow')]
random.Random(43).shuffle(plans)
for case,m,r in plans:
 z=json.loads(subprocess.check_output([sys.executable,str(p/'mask-stress.py'),case,'16',m],text=True));rows.append({**z,'repeat':r});print(case,m,r,z['ms'],flush=True)
for c in ('screenshot','roi','near-cap','solid-cap'):
 a=[x for x in rows if x['case']==c];assert len({x['sha256'] for x in a})==1
(p/'mask-timing-results.json').write_text(json.dumps(rows,indent=2)+'\n')
