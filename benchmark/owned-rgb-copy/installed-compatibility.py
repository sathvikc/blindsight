"""Actual old/new local installed targets under previous supported older dependencies; exact data only."""
from pathlib import Path
import sys,os,json,subprocess
P=Path(__file__).resolve().parent;F=json.loads((P/'freeze.json').read_text());exe,old,new=map(lambda x:Path(x).absolute(),sys.argv[1:4]);out=[]
for s in F['sources']:
 id=s['id'];opts=[{}]
 if id=='orientation6':opts.append({'coordinate_frame':'display'})
 if id=='icc-profile':opts.append({'color_mode':'icc-srgb'})
 if id=='gif-later':opts.append({'frame_index':1})
 if id=='tiff-page':opts.append({'page_index':1})
 for kw in opts:
  for job in ('context','stats-shapes'):
   args=kw if job=='context' else {**kw,'modules':['stats','structure','shapes']};pair=[]
   for variant,target,v in [('old',old,'0.46.0'),('new',new,'0.46.1')]:
    plan={'id':id,'job':job,'kwargs':args,'repeat':0,'variant':variant,'env':'compat','expected_version':v}
    pair.append(json.loads(subprocess.check_output([str(exe),'-I',str(P/'installed-worker.py'),json.dumps(plan)],text=True,env={**os.environ,'BLINDSIGHT_RGB_TARGET':str(target)})))
   assert pair[0]['proof']==pair[1]['proof'] and pair[0]['error']==pair[1]['error'],(id,job,kw,pair);out.extend(pair);print(id,job,kw,'exact',pair[0]['pillow'],pair[0]['numpy'],flush=True)
(P/'installed-compatibility.json').write_text(json.dumps(out,indent=2)+'\n');print('done',len(out))
