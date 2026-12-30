from pathlib import Path
import json,sys
from installed import call,cli,run_mcp,meta
from blindsight import image_occurrences as occ
cases=json.loads(Path('apng-freeze.json').read_text());rows=[]
orig=occ._opaque_rgb
for c in cases:
 seen=[]
 def trace(*a,**kw):
  seen.append(a[0].format);return orig(*a,**kw)
 occ._opaque_rgb=trace
 z=call(c,'exact');occ._opaque_rgb=orig
 if c['expected']=='animated_image':assert z['status']=='abstain'and z['reason']=='animated_image'and z['reason_source']==c['expected_source']and not seen
 else:assert z['status']=='complete'and z['count']==1 and len(seen)==2
 rows.append({'id':c['id'],'python':z,'decode_calls':seen})
for mode,strict,key in [('2025-06-18',False,'modern'),('2025-06-18',True,'strict'),('2024-11-05',False,'legacy')]:
 got,_=run_mcp(cases,mode,strict)
 for row,z in zip(rows,got):assert row['python']==z;row[key]=z
for c,row in zip(cases,rows):
 z=cli(c,'exact');assert z==row['python'];row['cli']=z
print(json.dumps({'meta':meta(),'rows':rows},indent=2))
