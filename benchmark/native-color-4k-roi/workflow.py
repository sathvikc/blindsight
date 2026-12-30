from pathlib import Path
import sys,json,subprocess,os,random
P=Path(__file__).resolve().parent;T=Path(sys.argv[1]).absolute();exe=Path(sys.argv[2]).absolute();rng=random.Random(291);cases=json.loads((P/'frozen-cases.json').read_text())['cases'];plans=[(c['id'],r) for c in cases for r in range(3)];rng.shuffle(plans);out=[]
(P/'workflow-plan.json').write_text(json.dumps({'protocol':'Same frozen actual source/ROI, explicit workflow choose first three listed literal colors in palette order, then exact region batch on same ROI. Strong direct manual recipe exports once, calls existing APIs twice using same derivative, maps original coordinate provenance explicitly. Scratch native ROI uses two source decodes because palette and batch remain stateless separate calls. Three paired fresh visits per source, exact whole result, source decode count and exports honest. No user/API changes.','plans':plans},indent=2)+'\n')
for id,i in plans:
 modes=['manual','closed'];rng.shuffle(modes);pair=[]
 for m in modes:
  x=json.loads(subprocess.check_output([str(exe),'-I',str(P/'workflow-worker.py'),id,m],text=True,env={**os.environ,'BLINDSIGHT_COLOR_TARGET':str(T)}));x['repeat']=i;pair.append(x);out.append(x);print(id,m,round(x['after']['VmHWM']/1024,2),round(x['wall_ms']),flush=True)
 assert pair[0]['result_sha']==pair[1]['result_sha']
(P/'workflow-results.json').write_text(json.dumps(out,indent=2)+'\n');print('exact',len(out))
