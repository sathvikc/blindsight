from pathlib import Path
from PIL import Image
import numpy as np,hashlib,json
r=np.random.default_rng(177);P=Path('inputs');records=[]
def save(name,a):
 p=P/(name+'.png');Image.fromarray(a).save(p);return str(p)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def plan(id,q,ref,expected):
 with Image.open(q)as qi,Image.open(ref)as ri:records.append(dict(id=id,query=q,reference=ref,query_size=list(qi.size),reference_size=list(ri.size),query_sha256=sha(q),reference_sha256=sha(ref),expected=expected))
q=r.integers(0,256,(256,256,3),dtype=np.uint8);a=r.integers(0,256,(2000,4000,3),dtype=np.uint8)
for x,y in ((129,19),(3500,1700),(1500,1000)):a[y:y+256,x:x+256]=q
a[1001,1501,0]^=1;plan('max8m-random',save('max8m-q',q),save('max8m-r',a),{'known_copies':[[129,19,385,275],[3500,1700,3756,1956]],'edited_copy':[1500,1000,1756,1256]})
q=np.full((1,1,3),77,np.uint8);a=np.full((2000,4000,3),77,np.uint8);plan('max8m-flat',save('max8m-flat-q',q),save('max8m-flat-r',a),{'count':8_000_000})
# Near-limit common anchor, query rare interior pixel not in source, cap honest if row work budget exhausted.
q=np.zeros((16,16,3),np.uint8);q[:,::2]=255;q[6,4,0]=254;a=np.zeros((2000,4000,3),np.uint8);a[:,::2]=255;plan('max8m-common-row-negative',save('max8m-common-q',q),save('max8m-common-r',a),{'count':0})
Path('stress-freeze.json').write_text(json.dumps(records,indent=2)+'\n')
