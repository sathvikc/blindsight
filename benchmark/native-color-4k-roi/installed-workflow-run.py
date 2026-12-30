from pathlib import Path
import sys,json,os,subprocess,random
P=Path(__file__).resolve().parent;exe=str(Path(sys.argv[1]).absolute());T=str(Path(sys.argv[2]).absolute());ref={r['id']:r['result_sha'] for r in json.loads((P/'workflow-results.json').read_text())};out=[];plans=[(id,k) for id in ref for k in range(3)];random.Random(2991).shuffle(plans)
for id,k in plans:
 r=json.loads(subprocess.check_output([exe,'-I',str(P/'installed-workflow.py'),id],env={**os.environ,'BLINDSIGHT_COLOR_TARGET':T},text=True));r['repeat']=k;assert r['result_sha']==ref[id];out.append(r);print(id,round(r['after']['VmHWM']/1024,2),round(r['wall_ms']),flush=True)
(P/'installed-workflow-results.json').write_text(json.dumps(out,indent=2)+'\n');print('exact',len(out))
