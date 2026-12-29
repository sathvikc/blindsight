"""Verify actual installed private grayscale helper against preceding dot."""
import numpy as np,json,hashlib,sys,importlib.metadata
from pathlib import Path
from blindsight.context import _luma8
refhash=hashlib.sha256();newhash=hashlib.sha256()
for start in range(0,1<<24,1<<20):
 q=np.arange(start,start+(1<<20),dtype=np.uint32)
 rgb=np.stack(((q>>16)&255,(q>>8)&255,q&255),axis=-1).astype(np.uint8).reshape(1024,1024,3)
 ref=np.dot(rgb[..., :3],[0.299,0.587,0.114]).astype(np.uint8);new=_luma8(rgb)
 assert np.array_equal(ref,new);refhash.update(ref.tobytes());newhash.update(new.tobytes())
rng=np.random.default_rng(80371)
for h,w in [(1,1),(1,1600),(1600,1),(256,1024),(257,1024),(1600,1599),(1599,1600),(700,800),(1025,1277),(19,5),(1600,1600),(31,45)]:
 arr=rng.integers(0,256,size=(h,w,3),dtype=np.uint8)
 for a in (arr,arr[::-1,::-1],arr[:,::2]):
  ref=np.dot(a[..., :3],[0.299,0.587,0.114]).astype(np.uint8);new=_luma8(a)
  assert new.flags.c_contiguous and new.dtype==np.uint8 and np.array_equal(ref,new)
result={'blindsight':importlib.metadata.version('blindsight'),'numpy':np.__version__,'opencv':importlib.metadata.version('opencv-python'),'triples':1<<24,'shape_controls':36,'mismatches':0,'original_sha256':refhash.hexdigest(),'installed_sha256':newhash.hexdigest()}
Path(sys.argv[1]).write_text(json.dumps(result,indent=2)+'\n');print(result)
