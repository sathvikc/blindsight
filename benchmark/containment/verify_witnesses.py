"""Audit returned side strip evidence against actual working raster pixels."""
from pathlib import Path
import json
import sys
import numpy as np
from blindsight.context import load_context

HERE=Path(__file__).resolve().parent
def verify(root):
    total=0
    for split in ('dev','confirm','public'):
        rows=json.loads((HERE/f'{split}-after.json').read_text())
        for name,row in rows.items():
            ctx=load_context(str(root/(name+'.png')))
            h,w=ctx.gray.shape
            frames=row['data']['frames']
            for frame in frames:
                mask=ctx.gray < frame['threshold']
                if frame['polarity']=='light': mask=~mask
                strips={}
                for side,box in frame['sides'].items():
                    l,t,r,b=[round(x*y) for x,y in zip(box,(w,h,w,h))]
                    assert 0<=l<r<=w and 0<=t<b<=h,(name,frame['id'],side,box)
                    strips[side]=(l,t,r,b)
                    assert np.any(np.all(mask[t:b,l:r],axis=1 if side in ('top','bottom') else 0)),(name,frame['id'],side)
                for s1,s2 in [('top','left'),('top','right'),('bottom','left'),('bottom','right')]:
                    a,b=strips[s1],strips[s2]
                    l,t,r,bot=max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])
                    assert l<r and t<bot and np.any(mask[t:bot,l:r]),(name,frame['id'],s1,s2)
                if frame['parent'] is not None:
                    a,b=frames[frame['parent']]['inner'],frame['box']
                    assert a[0]<b[0] and a[1]<b[1] and a[2]>b[2] and a[3]>b[3]
                total+=1
    print(f'{total} four-side witnesses and all emitted parent bounds verified')

if __name__=='__main__':
    verify(Path(sys.argv[1]))
