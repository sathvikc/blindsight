import json,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
plans=json.load(open('freeze.json'));out=[]
for site in ('picnic','milligram'):
 p=next(p for p in plans if p['id']==site+'-base-p16-body')
 # shorten shared intersection by one row and use wrong first coordinate by 1.
 boxes=[p['boxes'][0].copy(),p['boxes'][1].copy()]
 boxes[0][1]+=1;boxes[1][3]-=1
 out.append({**p,'id':site+'-wrong-offset-supplement','boxes':boxes})
# One source has transparent sample outside retained crop. Exported opaque ROI
# is a different source domain, not proof of original eligibility.
p=next(p for p in plans if p['id']=='picnic-base-p16-body')
a=np.array(Image.open(p['a']).convert('RGBA'));a[0,0,3]=0
f='raster/alpha-outside.png';Image.fromarray(a).save(f)
out.append({**p,'id':'alpha-outside','a':f,'sha_a':hashlib.sha256(Path(f).read_bytes()).hexdigest()})
Path('supplement-freeze.json').write_text(json.dumps(out,indent=2)+'\n')
print('supplement freeze',hashlib.sha256(Path('supplement-freeze.json').read_bytes()).hexdigest())
