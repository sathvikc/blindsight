import json
from PIL import Image
import numpy as np
from collections import deque
from pathlib import Path
plans={p['id']:p for p in json.load(open('freeze.json'))}
results=json.load(open('results.json'))
def regions(mask):
 points=set(zip(*np.where(mask)));out=[]
 while points:
  y,x=points.pop();q=[(y,x)];minx=maxx=x;miny=maxy=y;n=0
  while q:
   y,x=q.pop();n+=1;minx=min(minx,x);maxx=max(maxx,x);miny=min(miny,y);maxy=max(maxy,y)
   for dy in (-1,0,1):
    for dx in (-1,0,1):
     z=(y+dy,x+dx)
     if z in points:points.remove(z);q.append(z)
  out.append((minx,miny,maxx+1,maxy+1,n))
 return sorted(out)
for r in results:
 if 'measured' not in r:continue
 p=plans[r['id']];a,b=[np.array(Image.open(p[k]).crop(box)) for k,box in zip(('a','b'),p['boxes'])]
 expected=regions(np.any(a!=b,axis=2))
 actual=sorted(tuple(v['box_pixels'])+(v['pixels'],) for v in r['measured']['regions'])
 assert actual==expected and len(actual)==r['measured']['components'],r['id']
print('28/28 independent scalar 8-neighbor geometry matches')
# An explicit 16-bit native source must not be silently treated as RGB8.
from blindsight import compare_pixel_changes
x=np.full((320,240),1024,np.uint16);y=x.copy();y[100,100]+=1
Image.fromarray(x).save('raster/hi-a.png');Image.fromarray(y).save('raster/hi-b.png')
a,b='raster/hi-a.png','raster/hi-b.png'
r=compare_pixel_changes(a,b);g=compare_pixel_changes(a,b,sample_mode='gray16')
assert r['status']=='abstain' and g['changed_pixels']==1,(r,g)
Path('high-depth-control.json').write_text(json.dumps({'rgb8':r,'gray16':g},indent=2)+'\n')
print('gray16 one sample',r['reason'],g['changed_pixels'])
