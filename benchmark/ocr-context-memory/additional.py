"""Separate pre-declared repeat and negative control, retaining original cohort."""
from pathlib import Path
import json,hashlib,sys,subprocess,statistics
from PIL import Image
P=Path(__file__).resolve().parent;root=P.parent
original=json.loads((P/'frozen.json').read_text());ids=['fda','later','page','icc','alpha','display']
cases=[c for c in original if c['id'] in ids]
cases.append({'id':'actual-tiny','path':'blindsight/tests/fixtures/avif/white_1x1.avif','options':{},'dimensions':[1,1]})
for c in cases:
 digest=hashlib.sha256((root/c['path']).read_bytes()).hexdigest()
 if 'input_sha256' in c:assert digest==c['input_sha256']
 else:c['input_sha256']=digest
(P/'frozen-repeat.json').write_text(json.dumps(cases,indent=2)+'\n')
out=[]
for c in cases:
 for i,order in enumerate([['baseline','skip-working'],['skip-working','baseline'],['baseline','skip-working'],['skip-working','baseline']]):
  for v in order:
   r=subprocess.run([sys.executable,'-I',str(P/'measure.py'),'worker',v,c['id'],str(root/c['path']),json.dumps(c['options'])],capture_output=True,text=True)
   if r.returncode:
    # Both variants must fail identically before prepared work; exact error excerpt.
    out.append({'id':c['id'],'pair':i,'variant':v,'error':r.stderr.splitlines()[-1]})
   else:out.append({'pair':i,**json.loads(r.stdout)})
 vals=[x for x in out if x['id']==c['id']]
 if 'error' in vals[0]:assert len({x['error'] for x in vals})==1
 else:assert len({(x['digest'],x['text_digest'],x['engine_passes'],x['loads']) for x in vals})==1
 print(c['id'],vals[0].get('error') or [(v,round(statistics.median(x['wall_ms'] for x in vals if x['variant']==v),2),round(statistics.median(x['context_ms'] for x in vals if x['variant']==v),2),round(statistics.median(x['parent_hwm_kib'] for x in vals if x['variant']==v)/1024,2),vals[0]['pass'],vals[0]['engine_passes']) for v in ('baseline','skip-working')],flush=True)
 (P/'repeat-results.json').write_text(json.dumps(out,indent=2)+'\n')
