"""Run each frozen case through actual installed or checkout extract."""
import json,sys,time,hashlib
from pathlib import Path
import cv2
from blindsight import extract
from blindsight.context import load_context
from blindsight.modules import REGISTRY
cv2.setNumThreads(1)
root=Path(sys.argv[1]).resolve(); output=Path(sys.argv[2])
candidate=sys.argv[3]=='candidate'
optional={'mars','fermi','calculator0','cdc-doc','control-hidden','control-partial'}
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def capture(p,opts):
 t=time.monotonic();d=extract(str(p),**opts);elapsed=time.monotonic()-t
 j=d.to_json();m=j['modules'];return dict(modules={k:digest(v) for k,v in m.items()},ocr=m.get('ocr',{}).get('data'),codes=m.get('codes',{}).get('data'),seconds=round(elapsed,5),view=j.get('image_view'),json=digest(j),text=hashlib.sha256(d.to_text().encode()).hexdigest())
with output.open('w') as f:
 for row in json.loads((root/'manifest.json').read_text()):
  n=row['id'];results={}
  for role in ('source','reference','mutant'):
   if not row[role]:continue
   p=root/row[role]
   opts={'modules':[m.NAME for m in REGISTRY]} if n in optional else {}
   r=capture(p,opts)
   if n in ('control-hidden','control-visible'):r['zxing']=capture(p,{'modules':['codes'],'codes_backend':'zxing'})
   if candidate:
    ctx=load_context(str(p),composite_alpha=True)
    r['canonical_rgb']=hashlib.sha256(ctx.visual_pil.convert('RGB').tobytes()).hexdigest()
   results[role]=r
  print(n,flush=True);f.write(json.dumps(dict(id=n,results=results),ensure_ascii=False)+'\n');f.flush()
