import numpy as np,json,sys,time,hashlib,random
from pathlib import Path
weights=[0.299,0.587,0.114]
def original(rgb):return np.dot(rgb[..., :3],weights).astype(np.uint8)
def chunk(rgb,pixels):
 h,w=rgb.shape[:2];out=np.empty((h,w),np.uint8);n=max(1,pixels//w)
 for start in range(0,h,n):
  out[start:start+n]=np.dot(rgb[start:start+n,...,:3],weights).astype(np.uint8)
 return out
def direct(rgb):
 r,g,b=np.moveaxis(rgb,-1,0)
 return (r*.299+g*.587+b*.114).astype(np.uint8)
def integer(rgb):
 r,g,b=np.moveaxis(rgb.astype(np.uint32),-1,0);return ((299*r+587*g+114*b)//1000).astype(np.uint8)
variants={'row64k':lambda a:chunk(a,65536),'row128k':lambda a:chunk(a,131072),'row256k':lambda a:chunk(a,262144),'direct_float':direct,'integer_floor':integer}
counts={k:0 for k in variants};examples={k:[] for k in variants};boundary=0;basehash=hashlib.sha256();hs={k:hashlib.sha256() for k in variants}
for start in range(0,1<<24,1<<20):
 q=np.arange(start,start+(1<<20),dtype=np.uint32)
 rgb=np.stack(((q>>16)&255,(q>>8)&255,q&255),axis=-1).astype(np.uint8).reshape(1024,1024,3)
 ref=original(rgb);basehash.update(ref.tobytes())
 r,g,b=np.moveaxis(rgb.astype(np.uint32),-1,0);boundary+=np.count_nonzero((299*r+587*g+114*b)%1000==0)
 for name,fn in variants.items():
  arr=fn(rgb);hs[name].update(arr.tobytes());bad=np.argwhere(ref!=arr);counts[name]+=len(bad)
  for y,x in bad[:max(0,8-len(examples[name]))]:
   examples[name].append({'rgb':[int(v) for v in rgb[y,x]],'original':int(ref[y,x]),'candidate':int(arr[y,x])})
 print(start,counts,flush=True)
r=np.random.default_rng(75391);controls=[]
for i,(h,w) in enumerate([(1,1),(1,1600),(1600,1),(1599,1600),(1600,1599),(1600,1600),(1025,1277),(5,19),(39,71),(2,2),(81,713),(991,517)]):
 a=r.integers(0,256,size=(h,w,3),dtype=np.uint8)
 for mode,arr in [('contiguous',a),('reversed',a[::-1,::-1]),('strided',a[:,::2])]:
  ref=original(arr)
  result={k:int(np.count_nonzero(ref!=f(arr))) for k,f in variants.items()}
  assert all(result[k]==0 for k in ('row64k','row128k','row256k')), (h,w,mode,result)
  controls.append({'shape':list(arr.shape),'mode':mode,'mismatches':result})
report={'numpy':np.__version__,'python':sys.version,'triples':1<<24,'integer_luma_boundaries':int(boundary),'mismatches':counts,'first_examples':examples,'baseline_sha256':basehash.hexdigest(),'candidate_sha256':{k:v.hexdigest() for k,v in hs.items()},'shape_controls':controls}
print(json.dumps(report,indent=2));Path(sys.argv[1]).write_text(json.dumps(report,indent=2)+'\n')
assert all(counts[k]==0 for k in ('row64k','row128k','row256k'))
