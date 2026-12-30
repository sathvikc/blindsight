from pathlib import Path
import json,sys,random,subprocess,os
P=Path(__file__).resolve().parent;T=Path(sys.argv[1]).absolute();exe=Path(sys.argv[2]).absolute();cases=json.loads((P/'resource-freeze.json').read_text())['cases'];rng=random.Random(42819);plans=[{'id':c['id'],'job':j,'repeat':0,'modes':['closed','manual-closed']} for c in cases for j in ('palette','region','batch')]
for id in ('energy-chart','pure_ui','cap-rgb','cap-rgba','cap-la','cap-gray-key','cap-solid','alpha-outer-4k'):
 for j in ('palette','region','batch'):
  for i in (1,2):plans.append({'id':id,'job':j,'repeat':i,'modes':['closed','manual-closed']})
rng.shuffle(plans)
for p in plans:rng.shuffle(p['modes'])
(P/'closed-plan.json').write_text(json.dumps({'protocol':'Follow-up explicit core close after earlier with-context-only precompute hypothesis failed to release Pillow image core. Same frozen sources and exact ROI/hash/provenance; strongest direct caller export also explicitly closes original before measurements. 13×3 jobs first pair, targeted 2 additional balanced repeats on actual and near-cap adverse sources. Distinct ROI arrays aggregated <=8M, same matte/precision. Report all initial and follow-up results; old <=4M remains unchanged. No product changes.','plans':plans},indent=2)+'\n');ref={(r['id'],r['job']):r['result_sha'] for r in (json.loads(l) for l in (P/'resource-results.jsonl').read_text().splitlines())}
with (P/'closed-results.jsonl').open('w') as f:
 for a in plans:
  id,j,i=a['id'],a['job'],a['repeat']
  for m in a['modes']:
   r=json.loads(subprocess.check_output([str(exe),'-I',str(P/'resource-worker.py'),id,j,m],text=True,env={**os.environ,'BLINDSIGHT_COLOR_TARGET':str(T)}));r['repeat']=i;assert r['result_sha']==ref[id,j],(r,ref[id,j]);f.write(json.dumps(r)+'\n');f.flush();print(id,j,m,round(r['after']['VmHWM']/1024,2),round(r['wall_ms']),flush=True)
