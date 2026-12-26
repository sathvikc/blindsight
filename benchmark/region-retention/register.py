"""Independent baseline and unmodified BlindSight alignment, no retention code."""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import cv2
import numpy as np
from PIL import Image
from blindsight import locate_image, compare_images

cv2.setNumThreads(1)
cv2.setRNGSeed(463700)
HERE=Path(__file__).resolve().parent
manifest=json.loads((HERE/"manifest.json").read_text())
assets=Path(sys.argv[1])
out=Path(sys.argv[2])
def pixels(path):
    with Image.open(path) as im:
        return np.asarray(im.convert("L"))

def register(q,r):
    # Standard independent similarity RANSAC: SIFT, Lowe ratio .75,
    # unique train descriptor, >=8 inliers, >=.35 inlier ratio, adequate
    # spatial spread in both images; no ROI truth available to the matcher.
    a,b=pixels(q),pixels(r)
    sift=cv2.SIFT_create(nfeatures=3000)
    kp,des=sift.detectAndCompute(a,None); kr,der=sift.detectAndCompute(b,None)
    if des is None or der is None: return None
    matches=cv2.BFMatcher(cv2.NORM_L2).knnMatch(des,der,k=2)
    good={}
    for two in matches:
        if len(two)!=2:continue
        m,n=two
        if m.distance < .75*n.distance and (m.trainIdx not in good or m.distance < good[m.trainIdx].distance):
            good[m.trainIdx]=m
    if len(good)<8:return None
    x=np.float64([kp[m.queryIdx].pt for m in good.values()])
    y=np.float64([kr[m.trainIdx].pt for m in good.values()])
    fitted,mask=cv2.estimateAffinePartial2D(x,y,method=cv2.RANSAC,ransacReprojThreshold=3,maxIters=3000,confidence=.995,refineIters=10)
    if fitted is None or mask is None:return None
    mask=mask.ravel().astype(bool)
    if mask.sum()<8 or mask.mean()<.35:return None
    x,y=x[mask],y[mask]
    if np.any(np.ptp(x,axis=0)<np.array(a.shape[::-1])*.15) or cv2.contourArea(cv2.convexHull(x.astype(np.float32)))<.015*a.size:return None
    err=np.linalg.norm(x@fitted[:,:2].T+fitted[:,2]-y,axis=1)
    fitted[:,2]+=.5-fitted[:,:2]@np.array([.5,.5])
    return {"edge_matrix":fitted.tolist(),"inliers":int(mask.sum()),"max_residual_native_px":float(err.max())}

records=[]
for row in manifest["pairs"]:
    q,r=assets/row["query"],assets/row["reference"]
    for path,key in [(q,"query_hash"),(r,"reference_hash")]:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row[key],path
    started=time.monotonic()
    a=compare_images(q,r) if row["operation"]=="compare" else locate_image(q,r)
    locator_time=time.monotonic()-started
    started=time.monotonic()
    b=register(q,r)
    independent_time=time.monotonic()-started
    print(row["id"],row["kind"],a["status"],a.get("reason"),"baseline mapped",b is not None,flush=True)
    records.append(dict(id=row["id"],existing_location=a,opencv_baseline=b,existing_seconds=locator_time,opencv_seconds=independent_time))
out.write_text(json.dumps(records,indent=2)+"\n")
