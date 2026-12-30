from pathlib import Path
from PIL import Image
import json,hashlib
P=Path(__file__).resolve().parent;ROOT=P.parent;F=json.loads((P/'frozen-cases.json').read_text());cases=[]
for c in F['cases']:
 cases.append({**{k:c[k] for k in ('id','source','source_sha','size','box','colors')},'kind':'real','box2':c['box']})
# Explicit synthetic stress from previously frozen 4K pairwise study; not real independent source families.
for id,name in [('cap-solid','exact9m-a.png'),('cap-rgb','large-cap-a.png'),('cap-rgba','large-cap-rgba-a.png'),('cap-la','extra-gray-alpha-a.png'),('cap-alpha-outer','extra-la-outer.png'),('cap-gray-key','extra-gray-key-outer.png'),('ordinary-rgb','old-cap-a.png'),('alpha-outer-4k','outer-alpha.png')]:
 f=ROOT/'roi4k-study/rasters'/name
 if not f.exists():continue
 with Image.open(f) as im:size=list(im.size);mode=im.mode;format=im.format
 assert (size[0]>=2000 and size[1]>=1999);box=[0,0,2000,min(2000,size[1])];box2=[size[0]-2000,size[1]-min(size[1],2000),size[0],size[1]]
 cases.append(dict(id=id,source=str(f.relative_to(ROOT)),source_sha=hashlib.sha256(f.read_bytes()).hexdigest(),size=size,box=box,box2=box2,colors=['#ffffff','#000000','#010203'],kind='synthetic previously frozen stress',mode=mode,format=format))
(P/'resource-freeze.json').write_text(json.dumps({'protocol':'Resource study supplement frozen before measurements; all 5 real plans and 8 previously frozen synthetic stress rasters. Compare (manual) existing lossless crop export + actual API; (fullarray) current actual native full array path with scratch header cap raised only for externally prevalidated explicit allowed source; (roi) decode+validate whole source once, create RGB/white-matte pointwise native crop arrays, use same exact inventory and component primitives, single and batch ordered sequential ROI. Same interpreter and dependency files, fresh randomized triples, VmHWM before/after, 3 real repeats and 2 stress repeats. Source ≤9M, side≤4096, bytes≤32MiB, explicit ROI≤4M, aggregate all-explicit batch ≤8M, no alignment/partial source decode, no full image/run/connectivity widening. Compare exact full result (with provenance normalized for exported derivative), all negatives retained. Stress 4M ROI and two differing 4M ROI aggregate 8M (unless old ordinary canvas <4M each), all alpha/matte/source semantics as established, no implicit new format/bitdepth. Probe actual caller-configured Pillow limits and malformed/unsupported before any pixel loads separately. No product change.','cases':cases},indent=2)+'\n');print(hashlib.sha256((P/'resource-freeze.json').read_bytes()).hexdigest(),len(cases))
