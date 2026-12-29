"""Reproduce the separate authored-label counterexample on the installed wheel."""
import hashlib,json,runpy
from pathlib import Path
from blindsight import locate_text
D=Path(__file__).resolve().parent
f=json.loads((D/'close-labels-freeze.json').read_text());image=D/'close-labels.png'
assert hashlib.sha256(image.read_bytes()).hexdigest()==f['image_sha256']
assert hashlib.sha256((D/'close-labels.html').read_bytes()).hexdigest()==f['source_sha256']
assert [a['text'] for a in f['authored_labels']]==['Alpha','Beta']
r=locate_text(image,f['query'],max_gap_ratio=f['max_gap_ratio'])
assert r['observed_match_count']==1 and r['matches'][0]['gap_policy']=='within_limit'
m=r['matches'][0];assert m['gap_ratio']==15/34
for word,edges in zip(m['words'],[[20,36,119,70],[134,37,210,64]],strict=True):
    assert word['bbox']==[v/d for v,d in zip(edges,f['size']*2)]
runpy.run_path(str(D/'transport.py'))['check_transports'](image,f['query'],1,None,r)
r['source']=image.name
assert r==json.loads((D/'close-labels-result.json').read_text())
print('Two authored buttons, one observed sequence, ratio',m['gap_ratio'],'within limit across all transports.')
