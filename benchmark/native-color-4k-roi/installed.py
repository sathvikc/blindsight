from pathlib import Path
import json,sys,random,subprocess,os
P=Path(__file__).resolve().parent;exe=Path(sys.argv[1]).absolute();targets=dict(zip(('old','new'),[str(Path(x).absolute()) for x in sys.argv[2:4]]));rng=random.Random(83047);F=json.loads((P/'resource-freeze.json').read_text());frag=json.loads((P/'fragmentation-freeze.json').read_text());ref={(x['id'],x['job']):x['result_sha'] for x in (json.loads(l) for l in (P/'closed-results.jsonl').read_text().splitlines())};ref.update({(x['id'],x['job']):x['result_sha'] for x in json.loads((P/'fragment-results.json').read_text())});plans=[]
for typ,cases in [('primary',F['cases']),('fragment',frag['cases'])]:
 for c in cases:
  for j in ('palette','region','batch'):
   plans.append((typ,c['id'],j,0,['old','new']))
   if typ=='primary' and c['id'] in ('pure_ui','energy-chart','cap-rgb','cap-rgba','cap-la','cap-gray-key','alpha-outer-4k') or typ=='fragment':
    for i in (1,2):plans.append((typ,c['id'],j,i,['new']))
rng.shuffle(plans);out=[]
for typ,id,j,i,modes in plans:
 rng.shuffle(modes)
 for m in modes:
  r=json.loads(subprocess.check_output([str(exe),'-I',str(P/'installed-worker.py'),typ,id,j,m],text=True,env={**os.environ,'BLINDSIGHT_COLOR_TARGET':targets[m]}));r['repeat']=i;out.append(r);assert r['source_size'][0]*r['source_size'][1]>4_000_000 and m=='old' or r['result_sha']==ref[id,j],(id,j,m,r,ref[id,j]);print(typ,id,j,m,round(r['after']['VmHWM']/1024,1),round(r['wall_ms']),flush=True)
(P/'installed-results.json').write_text(json.dumps(out,indent=2)+'\n');print('done',len(out))
