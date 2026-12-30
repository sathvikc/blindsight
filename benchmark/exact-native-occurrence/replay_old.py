from pathlib import Path
import json,blindsight
from compare import timed,load
from blindsight.image_relation import _exact_translation_duplicates
cases=json.loads(Path('corpus-freeze.json').read_text())['cases']+json.loads(Path('derived-freeze.json').read_text());new={z['id']:z for z in json.loads(Path('comparison.json').read_text())};rows=[]
for c in cases:
 z=new[c['id']];a,_=timed(lambda:blindsight.find_occurrences(c['query'],c['reference']));b,_=timed(lambda:blindsight.locate_image(c['query'],c['reference']));row=dict(id=c['id'],old_occurrence=a,old_locator=b,occurrence_equal=a==z['old'],locator_equal=b==z['locator'])
 if c['scope']=='admitted':
  q,r=load(c);v=_exact_translation_duplicates(q,r);row.update(old_private=v,private_equal=v==z['private'])
 rows.append(row)
Path('old-parity.json').write_text(json.dumps(rows,indent=2)+'\n')
print(blindsight.__version__,len(rows),sum(r['occurrence_equal']for r in rows),sum(r['locator_equal']for r in rows),sum(r.get('private_equal',False)for r in rows))
