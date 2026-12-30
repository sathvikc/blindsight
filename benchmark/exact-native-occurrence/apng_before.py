from pathlib import Path
import json
from installed import call,meta
from blindsight import image_occurrences as occ
cases=json.loads(Path('apng-freeze.json').read_text());orig=occ._opaque_rgb;rows=[]
for c in cases:
 seen=[]
 def trace(*a,**kw):
  seen.append(a[0].format);return orig(*a,**kw)
 occ._opaque_rgb=trace
 z=call(c,'exact');occ._opaque_rgb=orig
 rows.append({'id':c['id'],'result':z,'decode_calls':seen})
print(json.dumps({'meta':meta(),'rows':rows},indent=2))
