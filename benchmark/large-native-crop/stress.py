"""Predeclared balanced fresh-process resource and refusal comparisons."""
from pathlib import Path
import random,json,subprocess,sys,statistics
P=Path(__file__).resolve().parent;exe=Path(sys.argv[1]).absolute();F=json.loads((P/'freeze.json').read_text())
def run(plan):return json.loads(subprocess.check_output([str(exe),'-I',str(P/'feasibility.py'),json.dumps(plan)],text=True))
plans=[]
for s in F['sources']:
 a=next(r for r in s['captures'] if r['kind']=='retina' and r['mode']=='base');b=next(r for r in s['captures'] if r['kind']=='retina' and r['mode']=='text')
 for method in ('native','direct_export','candidate'):
  plans.append(dict(case=s['id']+'-4k-roi',a=a['raster'],b=b['raster'],crop=a['crop'],method=method))
# Representative actual existing admitted full near-cap and crop (native no broadened limit).
plans += [dict(case='old-nearcap-full',a='old-cap-a.png',b='old-cap-b.png',method='native'),
          dict(case='old-nearcap-small',a='old-cap-a.png',b='old-cap-b.png',crop=[10,10,250,150],method='native'),
          dict(case='large-rgb-small',a='large-cap-a.png',b='large-cap-b.png',crop=[10,10,250,150],method='candidate'),
          dict(case='large-rgb-big',a='large-cap-a.png',b='large-cap-b.png',crop=[0,0,2000,2000],method='candidate'),
          dict(case='large-rgba-small',a='large-cap-rgba-a.png',b='large-cap-rgba-b.png',crop=[10,10,250,150],method='candidate'),
          dict(case='large-rgba-big',a='large-cap-rgba-a.png',b='large-cap-rgba-b.png',crop=[0,0,2000,2000],method='candidate'),
          dict(case='large-rgb-big-export',a='large-cap-a.png',b='large-cap-b.png',crop=[0,0,2000,2000],method='direct_export'),
          dict(case='large-rgba-big-export',a='large-cap-rgba-a.png',b='large-cap-rgba-b.png',crop=[0,0,2000,2000],method='direct_export')]
jobs=[{**p,'repeat':i} for i in range(3) for p in plans];random.Random(4450).shuffle(jobs)
rows=[]
for p in jobs:
 r=run(p);rows.append(r);print(p['case'],p['method'],p['repeat'],r['result'].get('status'),r['post']['VmHWM']/1024,flush=True)
(P/'stress-results.json').write_text(json.dumps(rows,indent=2)+'\n')
# Source controls are bounded and test refusal where current direct crop recipe has no global source verification.
controls=[
 dict(case='alpha-outside-roi',a='opaque-rgba.png',b='outer-alpha.png',crop=[39,88,261,172],method='candidate',reason='nonopaque_image'),
 dict(case='alpha-outside-direct-export',a='opaque-rgba.png',b='outer-alpha.png',crop=[39,88,261,172],method='direct_export',reason=None),
 dict(case='fully-opaque-rgba',a='opaque-rgba.png',b='edited-rgba.png',crop=[39,88,261,172],method='candidate',reason=None),
 dict(case='native-exif-tag',a='pure-retina-base-jpeg95.jpg',b='tagged-jpeg.jpg',crop=[39,88,261,172],method='candidate',reason=None),
 dict(case='native-4k-full-abstain',a='pure-retina-base.png',b='pure-retina-text.png',method='native',reason='input_cap'),
 dict(case='candidate-no-explicit-crop',a='pure-retina-base.png',b='pure-retina-text.png',method='candidate',reason='explicit_crop_required'),
 dict(case='whole-crop-too-large',a='pure-retina-base.png',b='pure-retina-text.png',crop=[0,0,3840,2160],method='candidate',reason='crop_cap'),
 dict(case='area-over',a='area-over.png',b='area-over.png',crop=[0,0,1,1],method='candidate',reason='input_cap'),
 dict(case='side-over',a='side-over.png',b='side-over.png',crop=[0,0,1,1],method='candidate',reason='input_cap'),
 dict(case='byte-over',a='bytes-over.png',b='bytes-over.png',crop=[0,0,1,1],method='candidate',reason='source_bytes_cap'),
 dict(case='caller-lower-limit',a='pure-retina-base.png',b='pure-retina-text.png',crop=[39,88,261,172],method='candidate',caller_limit=8294399,reason='error'),
 dict(case='truncated',a='truncated.png',b='pure-retina-text.png',crop=[39,88,261,172],method='candidate',reason='error'),
 dict(case='incompatible-dimensions',a='pure-retina-base.png',b='pure-ordinary-text.png',crop=[39,88,261,172],method='candidate',reason='different_dimensions')]
rs=[]
for p in controls:
 r=run(p);v=r['result'];why=v.get('reason',v.get('status') if v.get('status')=='error' else None);assert why==p['reason'],(p,r)
 if p['case'] in ('native-exif-tag','alpha-outside-direct-export'):assert v['changed_pixels']==0
 rs.append(r);print('control',p['case'],why,flush=True)
(P/'controls-results.json').write_text(json.dumps(rs,indent=2)+'\n')
