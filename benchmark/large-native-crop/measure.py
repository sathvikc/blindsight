from pathlib import Path
import json,subprocess,hashlib,sys
import numpy as np
from PIL import Image
from scipy import ndimage
from collections import Counter
P=Path(__file__).resolve().parent;O=P/'rasters';F=json.loads((P/'freeze.json').read_text());S=json.loads((P/'supplemental-freeze.json').read_text());sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest();assert S['base_freeze_sha256']==sha(P/'freeze.json')
for x in S['controls']:assert sha(O/x['file'])==x['sha256']
# Runner actual installed 0.44.0 wheel with exact package deps, evaluator independently uses SciPy.
exe=Path(sys.argv[1]).absolute()
def run(plan):
 return json.loads(subprocess.check_output([str(exe),'-I',str(P/'feasibility.py'),json.dumps(plan)],text=True))
def oracle(a,b,box,t=0):
 with Image.open(O/a) as im:A=np.array(im.crop(box).convert('RGB'))
 with Image.open(O/b) as im:B=np.array(im.crop(box).convert('RGB'))
 mask=np.abs(A.astype(np.int16)-B.astype(np.int16)).max(axis=2)>t
 labels,n=ndimage.label(mask,np.ones((3,3),np.uint8));counts=np.bincount(labels.ravel())[1:];h,w=mask.shape;regions=[]
 if n<=128:
  for (yy,xx),c in zip(ndimage.find_objects(labels),counts):
   z=[xx.start,yy.start,xx.stop,yy.stop];regions.append({'box_pixels':z,'pixels':int(c),'bbox':[z[0]/w,z[1]/h,z[2]/w,z[3]/h]})
  regions.sort(key=lambda r:(r['box_pixels'][1],r['box_pixels'][0],r['box_pixels'][3],r['box_pixels'][2],r['pixels']))
 return {'status':'compared' if n<=128 else 'component_cap','changed_pixels':int(mask.sum()),'changed_fraction':float(mask.mean()),'components':n,'regions_complete':n<=128,'regions':regions,'image_size':[w,h]}
def equal(r,expected):return {k:r[k] for k in expected}==expected
rows=[]
for s in F['sources']:
 p={(r['kind'],r['mode']):r for r in s['captures']}
 for r in p.values():assert sha(O/r['raster'])==r['sha256']
 for kind in ('ordinary','retina'):
  a=p[kind,'base'];box=a['crop']
  for m in ('repeat','text','line'):
   b=p[kind,m];plan={'source':s['id'],'kind':kind,'edit':m,'a':a['raster'],'b':b['raster'],'crop':box}
   expected=oracle(plan['a'],plan['b'],box);rs=[run({**plan,'method':v}) for v in ('native','direct_export','candidate')]
   for r in rs:
    v=r['result']
    if r['plan']['method']=='native' and kind=='retina':assert v['status']=='abstain' and v['reason']=='input_cap'
    else:assert equal(v,expected),(plan,r,expected)
   if kind=='retina':assert rs[-1]['result']['region']['box_pixels']==box
   rows.append({'plan':plan,'oracle':expected,'runs':rs});print(s['id'],kind,m,expected['changed_pixels'],flush=True)
 # Additional native 4K codec source, mixed PNG/JPEG and same JPEG.
 a=p['retina','base'];b=p['retina','text'];box=a['crop']
 for kind,aa,bb in [('mixed-jpeg',a['raster'],Path(b['raster']).stem+'-jpeg95.jpg'),('both-jpeg',Path(a['raster']).stem+'-jpeg95.jpg',Path(b['raster']).stem+'-jpeg95.jpg')]:
  for threshold in (0,16):
   plan={'source':s['id'],'kind':kind,'edit':'text','a':aa,'b':bb,'crop':box,'tolerance':threshold};expected=oracle(aa,bb,box,threshold);rs=[run({**plan,'method':v}) for v in ('native','direct_export','candidate')];assert rs[0]['result']['reason']=='input_cap'
   for r in rs[1:]:assert equal(r['result'],expected)
   rows.append({'plan':plan,'oracle':expected,'runs':rs});print(s['id'],kind,threshold,expected['changed_pixels'],flush=True)
 # Existing inspect_region-like general crop descriptor returns original metadata, not exact pairwise count.
 plan={'source':s['id'],'a':a['raster'],'b':b['raster'],'crop':box,'method':'inspect'};z=run(plan);rows.append({'plan':plan,'runs':[z]})
(P/'results.json').write_text(json.dumps(rows,indent=2)+'\n');print('plans',len(rows))
