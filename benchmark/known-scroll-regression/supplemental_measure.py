import json
from pathlib import Path
import numpy as np
from PIL import Image
from blindsight import compare_pixel_changes
from collections import deque
S=json.load(open('supplement-freeze.json')); results=[]
for p in S:
 a,b=[np.asarray(Image.open(p[k]).crop(box)) for k,box in zip(('a','b'),p['boxes'])]
 if p['id']=='alpha-outside':
  # deliberately separate explicit caller-export conversion, no assertion that
  # this is valid as native evidence for original source.
  old=compare_pixel_changes(p['a'],p['b'])
  assert old['status']=='abstain' and old['reason']=='nonopaque_image',old
  assert np.all(a[:,:,3]==255);a=a[:,:,:3]
 else:old=None
 names=[]
 for i,v in enumerate((a,b)):
  f=f"crops/{p['id']}-{i}.png";Image.fromarray(v).save(f);names.append(f)
 r=compare_pixel_changes(*names);n=int(np.any(a!=b,axis=2).sum());assert r['changed_pixels']==n
 results.append(dict(id=p['id'],source_result=old,result=r,direct=n))
 print(p['id'],n,old and old['reason'])
Path('supplement-results.json').write_text(json.dumps(results,indent=2)+'\n')
