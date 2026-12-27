"""Check the frozen exhaustive-oracle measurements and unchanged default evidence."""
import gzip,json,sys
from pathlib import Path

def read(p):
 p=Path(p);return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())
a,b=map(read,sys.argv[1:])
assert len(a['cases'])==len(b['cases'])==23
for x,y in zip(a['cases'],b['cases']):
 for k in ('id','group','options','modules','crop','full','sections','minimum_feasible','empty_subset_length','exhaustive_cap','projection'):
  assert x[k]==y[k],(x['id'],k)
 z=x['summary'];q=y['summary']
 assert q['no_feasible']==z['no_feasible'] and q['exact_oracle']==z['exact_oracle']+z['feasible_refused']+z['priority_misses']
 assert q['feasible_refused']==q['priority_misses']==y['difference_count_all_tested']==0
 for r,s in zip(x['practical'],y['practical']):
  assert r['budget']==s['budget'] and r['oracle']==s['oracle'] and r.get('oracle_size')==s.get('oracle_size')
  assert s.get('baseline_size')==s.get('oracle_size')
for name,start,end in [('real',0,11),('controls',11,18),('selected/crop',18,23),('all',0,23)]:
 print(name,{k:sum(r['summary'][k] for r in a['cases'][start:end]) for k in a['cases'][0]['summary']})
