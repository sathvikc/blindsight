from pathlib import Path
import json,sys,random,subprocess,os
P=Path(__file__).resolve().parent;T=Path(sys.argv[1]).absolute();exe=Path(sys.argv[2]).absolute();F=json.loads((P/'resource-freeze.json').read_text());rng=random.Random(7282);plans=[]
for c in F['cases']:
 for j in ('palette','region','batch'):
  for i in range(3 if c['kind']=='real' else 2):plans.append((c['id'],j,i))
rng.shuffle(plans);out=P/'resource-results.jsonl'
with out.open('w') as f:
 for id,j,i in plans:
  modes=['manual','fullarray','roi'];rng.shuffle(modes);records=[]
  for m in modes:
   a=subprocess.run([str(exe),'-I',str(P/'resource-worker.py'),id,j,m],text=True,capture_output=True,env={**os.environ,'BLINDSIGHT_COLOR_TARGET':str(T)},check=True);r=json.loads(a.stdout);r['repeat']=i;records.append(r);f.write(json.dumps(r)+'\n');f.flush();print(id,j,m,round(r['after']['VmHWM']/1024,2),round(r['wall_ms']),flush=True)
  assert len({x['result_sha'] for x in records})==1,(id,j,i,records)
print('exact',len(plans),'triples')
