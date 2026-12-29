from pathlib import Path
import sys,os,json,subprocess,random,statistics
P=Path(__file__).resolve().parent;F=json.loads((P/'freeze.json').read_text());base,ocr,old,new=map(lambda x:Path(x).absolute(),sys.argv[1:5]);jobs=[]
def add(id,job,kw=None,repeats=1,env='base'):
 for r in range(repeats):jobs.append(({'id':id,'job':job,'kwargs':kw or {},'repeat':r,'env':env},['old','new'] if r%2==0 else ['new','old']))
for id in ('arboretum','vondelpark','golden-hours','nist-page'):
 add(id,'context',repeats=3);add(id,'stats-shapes',{'modules':['stats','structure','shapes']},3);add(id,'visual',{'modules':['stats','colors','regions']},2);add(id,'default',repeats=2)
for s in F['sources'][4:]:
 add(s['id'],'context');add(s['id'],'stats-shapes',{'modules':['stats','structure','shapes']})
for id,kw in [('orientation6',{'coordinate_frame':'display'}),('icc-profile',{'color_mode':'icc-srgb'}),('gif-later',{'frame_index':1}),('tiff-page',{'page_index':1})]:
 add(id,'context',kw);add(id,'selector-api',{**kw,'modules':['stats','colors','tables'],'table_text':False})
for id in ('arboretum','nist-page','rgb-small'):
 add(id,'known-crop',{'modules':['stats','tables'],'crop':[.1,.2,.8,.9],'table_text':False});add(id,'pairwise-context');add(id,'ocr-context')
add('nist-page','mixed-ocr',{'modules':['ocr','tables','stats'],'table_text':False},2,'ocr');add('nist-page','only-ocr',{'modules':['ocr']},2,'ocr')
random.Random(4611).shuffle(jobs);rows=[]
for p,order in jobs:
 exe=base if p['env']=='base' else ocr;pair=[]
 for v in order:
  target=old if v=='old' else new;version='0.46.0' if v=='old' else '0.46.1';plan={**p,'variant':v,'expected_version':version};r=json.loads(subprocess.check_output([str(exe),'-I',str(P/'installed-worker.py'),json.dumps(plan)],text=True,env={**os.environ,'BLINDSIGHT_RGB_TARGET':str(target)}));rows.append(r);pair.append(r);print(p['id'],p['job'],v,p['repeat'],round(r['wall_ms'],1),round(r['post']['VmHWM']/1024,1),r['error'],flush=True)
  with (P/'installed-results.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
 assert pair[0]['proof']==pair[1]['proof'] and pair[0]['error']==pair[1]['error'],(p,pair)
(P/'installed-results.json').write_text(json.dumps(rows,indent=2)+'\n');print('done',len(rows))
