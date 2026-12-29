from pathlib import Path
import json,subprocess,sys,random,statistics
P=Path(__file__).resolve().parent;F=json.loads((P/'freeze.json').read_text());base,ocr=map(lambda p:Path(p).absolute(),sys.argv[1:3]);primary=['arboretum','vondelpark','golden-hours','nist-page'];jobs=[]
def add(id,job,kwargs=None,repeats=1,env='base'):
 for r in range(repeats):
  for variant in ('baseline','reuse'):jobs.append({'id':id,'job':job,'kwargs':kwargs or {},'repeat':r,'variant':variant,'env':env})
for id in primary:
 add(id,'context',repeats=5)
 add(id,'stats-shapes',{'modules':['stats','structure','shapes']},repeats=5)
 add(id,'visual',{'modules':['stats','colors','regions']},repeats=3)
 add(id,'default',repeats=3)
for s in F['sources'][4:]:
 id=s['id'];add(id,'context');add(id,'stats-shapes',{'modules':['stats','structure','shapes']})
for id,kw in [('orientation6',{'coordinate_frame':'display'}),('icc-profile',{'color_mode':'icc-srgb'}),('gif-later',{'frame_index':1}),('tiff-page',{'page_index':1})]:
 add(id,'context',kw);add(id,'selector-api',{**kw,'modules':['stats','colors','tables'],'table_text':False})
# Existing crop, pairwise context and private OCR-only paths (no copy change).
for id in ('arboretum','nist-page','rgb-small'):
 add(id,'known-crop',{'modules':['stats','tables'],'crop':[.1,.2,.8,.9],'table_text':False});add(id,'pairwise-context');add(id,'ocr-context')
add('nist-page','mixed-ocr',{'modules':['ocr','tables','stats'],'table_text':False},2,'ocr');add('nist-page','only-ocr',{'modules':['ocr']},2,'ocr')
random.Random(461).shuffle(jobs);rows=[]
for p in jobs:
 exe=base if p['env']=='base' else ocr;r=json.loads(subprocess.check_output([str(exe),'-I',str(P/'worker.py'),json.dumps(p)],text=True));rows.append(r);print(p['id'],p['job'],p['variant'],p['repeat'],round(r['wall_ms'],1),round(r['post']['VmHWM']/1024,1),r['reuse_hits'],r['error'],flush=True)
 # Checkpoint each measurement so a cloud reset cannot lose the trial.
 with (P/'results.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
(P/'results.json').write_text(json.dumps(rows,indent=2)+'\n');print('done',len(rows))
