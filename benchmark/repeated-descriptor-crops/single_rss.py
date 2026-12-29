import argparse,json,resource
from pathlib import Path
from measure import freeze,timing,direct,manual
p=argparse.ArgumentParser();p.add_argument('--rss',nargs=3);a=p.parse_args()
if a.rss:
 case,mode,modules=a.rss;c=next(c for c in freeze['sources'] if c['id']==case);f={'A':direct,'B':manual}[mode];f(c,modules.split(','));print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
else:
 out=[]
 for c in freeze['sources']:
  for mods in (['stats','colors'],['ocr','stats','colors']):
   t=timing({**c,'targets':c['targets'][:1]},mods);out.append(dict(id=c['id'],modules=mods,**t));print(c['id'],mods,t['median_ms'],flush=True)
 Path('single-timings.json').write_text(json.dumps(out,indent=2)+'\n')
