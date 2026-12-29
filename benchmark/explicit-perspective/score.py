"""Recompute predeclared recognition, geometry and negative counts from receipts."""
import json,collections
from pathlib import Path
P=Path(__file__).resolve().parent
out={}
for name in ('results','supplement-results'):
 data=json.loads((P/(name+'.json')).read_text());tab=collections.defaultdict(lambda:dict(expected=0,observed=0,all_centers=0,all_iou35=0,absent=0,negative_false=0,unlocated=0,extra_candidates=0,off_target_candidates=0,ocr_unavailable=0,cases=0))
 for c in data:
  for m in c['modes']:
   row=tab[c['kind']+'/'+m['mode']];row['cases']+=1
   for q in m['queries']:
    if q['negative']:
     row['absent']+=1;row['negative_false']+=bool(q['observed_count']);continue
    row['expected']+=1;row['observed']+=bool(q['observed_count'])
    row['all_centers']+=any(x.get('center_hits') and all(x['center_hits']) for x in q['matches'])
    row['all_iou35']+=any(x.get('ious') and min(x['ious'])>=.35 and all(x['center_hits']) for x in q['matches'])
    row['unlocated']+=sum(x['status']=='unlocated' for x in q['matches'])
    row['extra_candidates']+=max(0,(q['observed_count'] or 0)-1)
    row['off_target_candidates']+=sum('center_hits' in x and not all(x['center_hits']) for x in q['matches'])
    row['ocr_unavailable']+=q['status']=='ocr_unavailable'
 out[name]=dict(tab)
 print(name)
 for k,v in tab.items():print(k,v)
(P/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
