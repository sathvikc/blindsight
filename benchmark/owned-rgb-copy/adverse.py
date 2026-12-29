from pathlib import Path
import sys,json,random,subprocess,statistics
P=Path(__file__).resolve().parent;f=json.loads((P/'adverse-plan.json').read_text());base,ocr=map(lambda p:Path(p).absolute(),sys.argv[1:3]);jobs=[]
for p in f['plans']:
 for r in range(4):jobs.append((p,r,['baseline','reuse'] if r%2==0 else ['reuse','baseline']))
random.Random(4601).shuffle(jobs);rows=[]
for p,r,order in jobs:
 exe=base if p['env']=='base' else ocr;pair=[]
 for v in order:
  plan={**p,'repeat':r,'variant':v};w=json.loads(subprocess.check_output([str(exe),'-I',str(P/'narrow-worker.py'),json.dumps(plan)],text=True));rows.append(w);pair.append(w);print(p['id'],p['job'],r,v,round(w['wall_ms'],1),round(w['post']['VmHWM']/1024,1),flush=True)
 assert pair[0]['proof']==pair[1]['proof'] and pair[0]['error']==pair[1]['error'],(p,r,pair)
(P/'adverse-results.json').write_text(json.dumps(rows,indent=2)+'\n');print('done',len(rows))
