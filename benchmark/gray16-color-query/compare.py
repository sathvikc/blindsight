"""Compare same-build baseline/candidate against frozen truth without retuning."""
import json,sys
from pathlib import Path
root,base,new=map(Path,sys.argv[1:])
m=json.loads((root/'frozen.json').read_text());a={x['id']:x for x in json.loads(base.read_text())['rows']};b={x['id']:x for x in json.loads(new.read_text())['rows']}
assert a.keys()==b.keys()
for c in m['cases']:
 if c['kind']=='positive':assert b[c['id']]['oracle_exact'],c['id']
 else:assert a[c['id']]==b[c['id']],c['id']
print('Scoped positive exact old/new:',sum(r.get('oracle_exact',False) for r in a.values()),sum(r.get('oracle_exact',False) for r in b.values()))
print('Unchanged/refused exact:',sum(r['kind']!='positive' for r in m['cases']))
