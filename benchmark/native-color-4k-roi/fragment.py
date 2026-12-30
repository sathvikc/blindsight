from pathlib import Path
import os,sys,json,subprocess,random
P=Path(__file__).resolve().parent;T=Path(sys.argv[1]).absolute();exe=Path(sys.argv[2]).absolute();rnd=random.Random(3404);out=[]
for id in ('fragmented-9m','fragmented-4m'):
 for job in ('region','batch','palette'):
  for repeat in (0,1):
   modes=['fullarray','closed','manual-closed'];rnd.shuffle(modes);r=[]
   for mode in modes:
    x=json.loads(subprocess.check_output([str(exe),'-I',str(P/'fragment-worker.py'),id,job,mode],text=True,env={**os.environ,'BLINDSIGHT_COLOR_TARGET':str(T)}));x['repeat']=repeat;r.append(x);out.append(x);print(id,job,mode,round(x['after']['VmHWM']/1024,1),flush=True)
   assert len({x['result_sha'] for x in r})==1
(P/'fragment-results.json').write_text(json.dumps(out,indent=2)+'\n');print('exact',len(out))
