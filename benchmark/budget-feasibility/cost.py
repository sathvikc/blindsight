"""Local formatter-only time; extraction happens outside the measured loop."""
import json,os,statistics,sys,time
from pathlib import Path
from blindsight import extract,__version__
HERE=Path(__file__).resolve().parent;inputs=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve()
F=json.loads((HERE/'frozen.json').read_text());os.chdir(inputs)
rows=[]
for id,budget in [('mars',800),('cdc-chart',1200),('archive',800),('museum-tools',1200)]:
 s=next(r for r in F['sources'] if r['id']==id)
 d=extract(s['file'],**s['options'])
 assert len(d.to_text())>budget and len(d.to_text(max_chars=budget))<=budget
 for _ in range(5):d.to_text(max_chars=budget)
 samples=[]
 for _ in range(5):
  start=time.perf_counter_ns()
  for _ in range(100):d.to_text(max_chars=budget)
  samples.append((time.perf_counter_ns()-start)/100/1000)
 rows.append({'id':id,'budget':budget,'samples_us_per_render':samples,'median_us':statistics.median(samples)})
out.write_text(json.dumps({'version':__version__,'rows':rows},indent=2)+'\n')
