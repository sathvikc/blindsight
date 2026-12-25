"""Recheck actual full and crop payloads after the final malformed-metadata guard."""
from pathlib import Path
import gzip,hashlib,json,sys
from unittest.mock import patch
import cv2,numpy as np
from blindsight import extract
from blindsight.context import load_context
from blindsight.modules import REGISTRY
from blindsight import mcp_server as mcp

cv2.setNumThreads(1)
root=Path(sys.argv[1]);benchmark=Path(__file__).parent
rows=json.loads((benchmark/'manifest.json').read_text())
with gzip.open(benchmark/'candidate.jsonl.gz','rt') as f:
    prior={r['id']:r for r in map(json.loads,f)}
names=[m.NAME for m in REGISTRY]
opts=dict(coordinate_frame='display',ocr_word_extents=True)
def pixels(p,frame='native'):
    ctx=load_context(str(p),composite_alpha=True,coordinate_frame=frame)
    h=hashlib.sha256(np.asarray(ctx.visual_pil.convert('RGB')).tobytes()).hexdigest()
    ctx.pil.close()
    return h
for row in rows:
    p=root/row['file'];r=prior[row['id']]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256']
    if row['kind']=='reject':
        for call in (lambda:extract(str(p),modules=['stats'],**opts),lambda:mcp._extract_from_source(str(p),modules=['stats'],crop=(.10,.16,.66,.81),**opts)):
            try:call()
            except ValueError:pass
            else:raise AssertionError(row['id'])
        print(json.dumps(dict(id=row['id'],refused=True)),flush=True);continue
    assert pixels(p,'display')==r['pixel_sha256']==row['display_sha256']
    d=extract(str(p),modules=names,**opts).to_json();d.pop('source')
    assert d==r['descriptor'],row['id']
    witness=[];run=mcp.extract_selected
    def spy(path,*args,**kwargs):
        witness.append(pixels(path));return run(path,*args,**kwargs)
    with patch.object(mcp,'extract_selected',spy):
        crop=mcp._extract_from_source(str(p),modules=names,crop=(.10,.16,.66,.81),**opts).to_json()
    crop.pop('source')
    assert witness==[r['crop_sha256']] and crop==r['crop'],row['id']
    print(json.dumps(dict(id=row['id'],full=True,crop=True,pixel_sha256=r['pixel_sha256'],crop_sha256=r['crop_sha256'])),flush=True)
