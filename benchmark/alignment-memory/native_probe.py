"""Diagnostic-only pure OpenCV SIFT memory probe, in a fresh process."""
from __future__ import annotations
import argparse,hashlib,json,resource,time
import cv2
import numpy as np
def main():
 p=argparse.ArgumentParser();p.add_argument('--threads',type=int);p.add_argument('--features',type=int,default=1800);p.add_argument('--flat',action='store_true');a=p.parse_args()
 # A diagnostic in its own process, never a library/runtime setting.
 if a.threads is not None:cv2.setNumThreads(a.threads)
 rng=np.random.default_rng(522)
 rgb=np.full((1200,1200,3),100,np.uint8) if a.flat else rng.integers(20,230,(1200,1200,3),dtype=np.uint8)
 gray=np.dot(rgb,[.299,.587,.114]).astype(np.uint8);del rgb
 initial=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 t=time.perf_counter();kp,d=cv2.SIFT_create(nfeatures=a.features).detectAndCompute(gray,None);elapsed=time.perf_counter()-t
 digest=hashlib.sha256()
 for k in kp:digest.update(repr((k.pt,k.size,k.angle,k.response,k.octave,k.class_id)).encode())
 if d is not None:digest.update(d.tobytes())
 print(json.dumps({'opencv':cv2.__version__,'threads':cv2.getNumThreads(),'configured_features':a.features,'flat':a.flat,'before_peak_kib':initial,'peak_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'keypoints':len(kp),'seconds':elapsed,'digest':digest.hexdigest()}))
if __name__=='__main__':main()
