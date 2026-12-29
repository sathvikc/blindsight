"""Exact correctness controls in previously maintained lowest-version disposable dependencies, wheel only target."""
import sys,os,json,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;F=json.loads((P/'freeze.json').read_text());exe=Path(sys.argv[1]).absolute();target=Path(sys.argv[2]).absolute();out=[]
for s in F['sources']:
 id=s['id'];opts=[{}]
 if id=='orientation6':opts.append({'coordinate_frame':'display'})
 if id=='icc-profile':opts.append({'color_mode':'icc-srgb'})
 if id=='gif-later':opts.append({'frame_index':1})
 if id=='tiff-page':opts.append({'page_index':1})
 for kw in opts:
  for job in ('context','stats-shapes'):
   args=kw if job=='context' else {**kw,'modules':['stats','structure','shapes']};pair=[]
   for variant in ('baseline','reuse'):
    plan={'id':id,'job':job,'kwargs':args,'repeat':0,'variant':variant,'env':'compat'}
    pair.append(json.loads(subprocess.check_output([str(exe),'-I',str(P/'compat-worker.py'),json.dumps(plan)],text=True,env={**os.environ,'BLINDSIGHT_RGB_COMPAT_TARGET':str(target)})))
   assert pair[0]['proof']==pair[1]['proof'] and pair[0]['error']==pair[1]['error'],(id,job,kw,pair);out.extend(pair);print(id,job,kw,'exact',pair[0]['pillow'],pair[0]['numpy'],flush=True)
(P/'compat-results.json').write_text(json.dumps(out,indent=2)+'\n');print('done',len(out))
