from pathlib import Path
from PIL import Image
import numpy as np,hashlib,json
P=Path('inputs');cases=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(n,a):
 p=P/(n+'.png');Image.fromarray(a).save(p);return str(p)
def add(id,q,r,scope,expect):
 with Image.open(q)as qi,Image.open(r)as ri:cases.append(dict(id=id,query=q,reference=r,query_sha256=sha(q),reference_sha256=sha(r),query_size=list(qi.size),reference_size=list(ri.size),scope=scope,expected=expect))
q=np.zeros((8,8,3),np.uint8);q[:,::2]=255;q[2,2]=0;r=np.zeros((256,256,3),np.uint8);r[:,::2]=255
add('anchor-collision-negative',save('supp-collision-q',q),save('supp-collision-r',r),'admitted',{'count':0,'note':'all candidate stripes differ in unselected interior pixel; no new rare color'})
q=np.zeros((8,8,3),np.uint8);q[:,::2]=255;r=np.zeros((2000,4000,3),np.uint8);r[:,::2]=255
add('max8m-periodic',save('supp-periodic-q',q),save('supp-periodic-r',r),'admitted',{'count':(2000-8+1)*((4000-8)//2+1),'note':'even x starts across all valid y'})
r=np.empty((2000,4000,4),np.uint8);r[:]=[17,34,51,255];q=np.full((8,8,3),[17,34,51],np.uint8);qp=save('supp-rgba-q',q)
add('max8m-opaque-rgba',qp,save('supp-rgba-r',r),'admitted',{'count':(2000-8+1)*(4000-8+1)})
r[-1,-1,3]=0;add('max8m-nonopaque-corner',qp,save('supp-rgba-nonopaque',r),'nonopaque_image',{'note':'whole-source opacity must fail even though many other windows opaque'})
Path('supplemental-freeze.json').write_text(json.dumps(cases,indent=2)+'\n')
