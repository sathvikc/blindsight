from pathlib import Path
import subprocess,sys,json,random
ids=['spectre-1-group-0','spectre-2-group-1','uikit-1-group-0','gnometris-cyan','scatter-tiny-center','flat-overlap','periodic-overlap','work-cap-negative','opaque-rgba','byte-cap']
plans=[(i,m)for i in ids for m in ('rows','direct')for _ in range(3)]
random.Random(43).shuffle(plans);rows=[]
for i,m in plans:
 q=subprocess.run([sys.executable,'resource_probe.py',i,m],capture_output=True,text=True,check=True);rows.append(json.loads(q.stdout));Path('resource-runs.json').write_text(json.dumps(rows,indent=2)+'\n')
print('completed',len(rows),'fresh processes')
