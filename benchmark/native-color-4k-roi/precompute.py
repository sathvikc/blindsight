from pathlib import Path
import json,sys,random,subprocess,os
P=Path(__file__).resolve().parent; T=Path(sys.argv[1]).absolute();exe=Path(sys.argv[2]).absolute();cases=json.loads((P/'resource-freeze.json').read_text())['cases'];rng=random.Random(1822);plans=[{'id':c['id'],'job':j,'repeat':0,'modes':['precompute']} for c in cases for j in ('palette','region','batch')]
# Additional matched repeats on actual large sources and adverse/near-cap memory families, separately declared after first resource prototype.
for id in ('energy-chart','pure_ui','cap-rgb','cap-rgba','cap-la','cap-gray-key','cap-alpha-outer','cap-solid','ordinary-rgb'):
 for j in ('palette','region','batch'):
  for i in (1,2):plans.append({'id':id,'job':j,'repeat':i,'modes':['precompute','roi']})
rng.shuffle(plans)
for a in plans:rng.shuffle(a['modes'])
(P/'precompute-plan.json').write_text(json.dumps({'protocol':'Candidate strategy follow-up after initial scratch resource comparison. Same frozen sources/ROI/provenance and common exact wheel/dependencies; prepare only distinct ROI arrays bounded by aggregate 8M measured visits, close full decoded source before measuring color, compare initial results and targeted fresh paired repeat of earlier streaming ROI approach. All cases retained; no source/threshold changes. Ordinary <=4M is control only, product remains old path. No post-hoc universal speed claim.','plans':plans},indent=2)+'\n')
ref={(r['id'],r['job']):r['result_sha'] for r in (json.loads(l) for l in (P/'resource-results.jsonl').read_text().splitlines())};out=P/'precompute-results.jsonl'
with out.open('w') as f:
 for a in plans:
  id,j,i=a['id'],a['job'],a['repeat']
  for m in a['modes']:
   r=json.loads(subprocess.check_output([str(exe),'-I',str(P/'resource-worker.py'),id,j,m],text=True,env={**os.environ,'BLINDSIGHT_COLOR_TARGET':str(T)}));r['repeat']=i;assert r['result_sha']==ref[id,j],(r,ref[id,j]);f.write(json.dumps(r)+'\n');f.flush();print(id,j,m,round(r['after']['VmHWM']/1024,2),round(r['wall_ms']),flush=True)
