"""Replay fixed pixels, crop witnesses, actual modules and metadata from installed package."""
from pathlib import Path
import hashlib,json,sys,time
from unittest.mock import patch
import cv2,numpy as np
from blindsight import extract
from blindsight.context import load_context
from blindsight.modules import REGISTRY
from blindsight import mcp_server as mcp

cv2.setNumThreads(1)
root=Path(sys.argv[1]).resolve(); candidate=sys.argv[2]=='candidate'
rows=json.loads((root/'manifest.json').read_text())
names=[m.NAME for m in REGISTRY]
visual=[x for x in names if x!='exif']
def digest(a):return hashlib.sha256(a).hexdigest()
def pixels(p,opts):
    ctx=load_context(str(p),composite_alpha=True,**opts)
    result=digest(np.asarray(ctx.visual_pil.convert('RGB')).tobytes())
    ctx.pil.close()
    return result
def descriptor(p,opts,modules=names):
    t=time.perf_counter()
    r=extract(str(p),modules=modules,ocr_word_extents=True,**opts).to_json()
    r.pop('source')
    return r,time.perf_counter()-t
def crop(p,opts):
    # Observe the actual static crop written by MCP, not the intended box.
    witness=[]
    run=mcp.extract_selected
    def spy(path,*args,**kwargs):
        witness.append(pixels(path,{}))
        return run(path,*args,**kwargs)
    with patch.object(mcp,'extract_selected',spy):
        d=mcp._extract_from_source(str(p),modules=names,crop=(.10,.16,.66,.81),
                                   ocr_word_extents=True,**opts).to_json()
    d.pop('source')
    assert len(witness)==1
    return d,witness[0]
for row in rows:
    p=root/row['file'];assert digest(p.read_bytes())==row['sha256']
    r=dict(id=row['id'],kind=row['kind'])
    opts={'coordinate_frame':'display'} if candidate else {}
    if row['kind']=='reject':
        if candidate:
            try:extract(str(p),modules=['stats'],**opts)
            except ValueError as e:r['refused']=str(e)
            else:r['refused']=False
            try:crop(p,opts)
            except ValueError as e:r['crop_refused']=str(e)
            else:r['crop_refused']=False
        print(json.dumps(r),flush=True);continue
    r['pixel_sha256']=pixels(p,opts)
    r['descriptor'],r['seconds']=descriptor(p,opts)
    r['crop'],r['crop_sha256']=crop(p,opts)
    if candidate:
        r['reference'],_=descriptor(root/row['reference'],{},visual)
        r['crop_reference'],_=descriptor(root/row['crop_reference'],{},visual)
        r['default'],_=descriptor(p,{})
        r['default_crop'],r['default_crop_sha256']=crop(p,{})
    print(json.dumps(r,ensure_ascii=False),flush=True)
