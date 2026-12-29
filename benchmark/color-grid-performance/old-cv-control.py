import json,cv2,numpy as np,importlib.metadata
from pathlib import Path
from collections import Counter
from blindsight.modules.colors import _cell_dominant
rng=np.random.default_rng(462215)
for i in range(700):
 h,w=map(int,rng.integers(1,49,2));a=rng.integers(0,256,size=(h,w*2,3),dtype=np.uint8)[:,::2]
 if i%7==0:a[:]=(31,63,95)
 if i%11==0:a=a[::-1,::-1]
 points=[tuple(map(int,p)) for row in a for p in row]
 def bucket(p):return tuple(v//32 for v in p)
 counts=Counter(map(bucket,points));top=min(counts,key=lambda k:(-counts[k],k));sel=[p for p in points if bucket(p)==top]
 expected=tuple(sum(p[k] for p in sel)//len(sel) for k in range(3));assert _cell_dominant(a)==expected,(i,expected)
a=np.full((534,534,3),255,np.uint8);assert _cell_dominant(a)==(255,255,255);a[:, :267]=(0,31,32);a[:267,:267]=(31,0,63);assert _cell_dominant(a)==(15,15,47)
a=np.array([(r*32+31,g*32+31,b*32+31) for r in range(8) for g in range(8) for b in range(8)],np.uint8)[::-1].reshape(16,32,3);assert _cell_dominant(a)==(31,31,31)
out={'opencv':cv2.__version__,'numpy':np.__version__,'Pillow':importlib.metadata.version('Pillow'),'blindsight':importlib.metadata.version('blindsight'),'scalar_control_cases':700,'max_cell_and_all_bucket_tie':True}
Path('performance-next/old-cv-results.json').write_text(json.dumps(out,indent=2)+'\n');print(out)
