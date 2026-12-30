import json,hashlib,math
import numpy as np
from PIL import Image
from pathlib import Path
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
C=json.load(open('captures.json')); D={(c['site'],c['label']):c for c in C['captures']}
plans=[]
def plan(name,a,b,mode):
 if a['width']!=b['width']: boxes=None
 else:
  top=lambda c: math.ceil(max([min(c['height'],t['bottom']) for t in c['top']]+[0]))+8 if c['top'] and mode=='body' else 0
  lo=max(a['scroll']+top(a),b['scroll']+top(b));hi=min(a['scroll']+a['height'],b['scroll']+b['height'])
  boxes=[[0,lo-a['scroll'],a['width'],hi-a['scroll']],[0,lo-b['scroll'],b['width'],hi-b['scroll']]] if lo<hi else None
 plans.append(dict(id=name,a=a['file'],b=b['file'],sha_a=sha(a['file']),sha_b=sha(b['file']),offset=b['scroll']-a['scroll'],boxes=boxes,mode=mode))
for site in ['picnic','milligram']:
 for left,right in [('base','p1'),('base','p4'),('base','p16'),('base','p180'),('p180','base'),('base','short'),('base','mobile')]:
  if (site,left) not in D or (site,right) not in D: continue
  a,b=D[site,left],D[site,right]
  for mode in ['full','body']: plan(f'{site}-{left}-{right}-{mode}',a,b,mode)
 if (site,'p16') in D and (site,'base') in D:
  p=next(p for p in plans if p['id']==f'{site}-base-p16-body')
  a,b=[np.array(Image.open(p[k])) for k in ('a','b')]
  aa,bb=[v[y0:y1,x0:x1] for v,(x0,y0,x1,y1) in zip((a,b),p['boxes'])]
  found=np.argwhere(np.all(aa==bb,axis=2)&np.any(aa<250,axis=2))
  found=found[(found[:,0]>8)&(found[:,1]>8)&(found[:,0]<len(aa)-8)&(found[:,1]<aa.shape[1]-8)]
  if len(found):
   y,x=map(int,found[0]);x+=p['boxes'][1][0];y+=p['boxes'][1][1];b[y,x,0]^=1
   f=f'raster/{site}-edit.png';Image.fromarray(b).save(f)
   plans.append({**p,'id':site+'-single-edit','b':f,'sha_b':sha(f),'edited_pixel_second':[x,y]})
  # Caller-known wrong shift, not an inferred incorrect scroll.
  q=dict(p);q['id']=site+'-wrong-offset';q['boxes']=[p['boxes'][0].copy(),p['boxes'][1].copy()];q['boxes'][0][1]+=1;q['boxes'][0][3]+=1
  if q['boxes'][0][3]<=D[site,'base']['height']:plans.append(q)
for name,period in [('blank',0),('periodic',8)]:
 a=np.full((320,240,3),255,np.uint8)
 if period:a[::period]=0
 for c in ['a','b']:Image.fromarray(a).save(f'raster/{name}-{c}.png')
 plans.append(dict(id=name,a=f'raster/{name}-a.png',b=f'raster/{name}-b.png',offset=16,boxes=[[0,16,240,320],[0,0,240,304]],mode='synthetic',sha_a=sha(f'raster/{name}-a.png'),sha_b=sha(f'raster/{name}-b.png')))
Path('freeze.json').write_text(json.dumps(plans,indent=2)+'\n')
print('freeze',len(plans),sha('freeze.json'))
