"""Frozen comparison. Every method receives only a decoded image."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from PIL import Image,ImageChops

HERE=Path(__file__).parent
fixtures,out=map(Path,sys.argv[1:])
rows=json.loads((HERE/'frozen.json').read_text())

def corners(a):
    return np.median([a[0,0],a[0,-1],a[-1,0],a[-1,-1]],axis=0).astype(np.int16)

def exact(im):
    if im.mode=='RGBA':
        return im.getchannel('A').getbbox()
    return ImageChops.difference(im,Image.new('RGB',im.size,im.getpixel((0,0)))).getbbox()

def cv(im):
    a=np.asarray(im)
    if im.mode=='RGBA':
        mask=(a[:,:,3]!=0).astype(np.uint8)
    else:
        c=corners(a)
        mask=cv2.bitwise_not(cv2.inRange(a,np.maximum(c-8,0).astype(np.uint8),np.minimum(c+8,255).astype(np.uint8)))
    x,y,w,h=cv2.boundingRect(mask)
    return (x,y,x+w,y+h) if w and h else None

def count_prefix(b):
    return int(np.argmax(~b)) if not b.all() else len(b)

def robust(im):
    a=np.asarray(im)
    if im.mode=='RGBA':
        ys,xs=np.nonzero(a[:,:,3])
        return (int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1) if xs.size else None
    m=np.max(np.abs(a.astype(np.int16)-corners(a)),axis=2)<=8
    if m.all(): return None
    rows,cols=m.mean(axis=1)>=.995,m.mean(axis=0)>=.995
    l,t,r,b=count_prefix(cols),count_prefix(rows),count_prefix(cols[::-1]),count_prefix(rows[::-1])
    w,h=im.size
    if not ((l>=2 and r>=2) or (t>=2 and b>=2)):
        return (0,0,w,h)
    if w-l-r<4 or h-t-b<4 or (~m[t:h-b,l:w-r]).mean()<.05:
        return None
    return l,t,w-r,h-b

def ffmpeg(path):
    p=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','info','-threads','1',
        '-i',str(path),'-vf','format=yuv444p,cropdetect=limit=24/255:round=2:skip=0','-frames:v','1',
        '-f','null','-'],capture_output=True,text=True,timeout=30)
    boxes=re.findall(r'crop=(-?\d+):(-?\d+):(-?\d+):(-?\d+)',p.stderr)
    if not boxes: return None, p.returncode
    w,h,x,y=map(int,boxes[-1])
    if min(w,h)<=0 or min(x,y)<0: return None,p.returncode
    return (x,y,x+w,y+h),p.returncode

def score(row,box):
    gold=row['truth']
    full=[0,0,*row['size']]
    if box is not None: box=list(map(int,box))
    err=max(abs(a-b) for a,b in zip(box,gold)) if box is not None and gold is not None else None
    omitted=None
    if gold is not None and box is not None:
        a,b,c,d=gold;x,y,r,s=box
        omitted=(c-a)*(d-b)-max(0,min(c,r)-max(a,x))*max(0,min(d,s)-max(b,y))
    return dict(box=box,exact=box==gold,max_edge_error=err,within2=err is not None and err<=2,
                omitted_declared_rectangle_pixels=omitted,
                proposed_nonfull=box is not None and box!=full)

results=[]
for row in rows:
    path=fixtures/row['file']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
    methods={}
    with Image.open(path) as im:
        im.load()
        assert hashlib.sha256(im.tobytes()).hexdigest()==row['pixel_sha256']
        for n,f in [('pillow_exact',exact),('opencv_tolerance',cv),('robust_line',robust)]:
            times=[];boxes=[]
            for _ in range(5):
                start=perf_counter();boxes.append(f(im));times.append(1000*(perf_counter()-start))
            assert all(x==boxes[0] for x in boxes)
            methods[n]=dict(score(row,boxes[0]),median_ms=round(float(np.median(times)),5))
    if row['kind'] in ('raw','black','jpeg'):
        start=perf_counter();box,rc=ffmpeg(path)
        methods['ffmpeg_black']=dict(score(row,box),returncode=rc,process_ms=round((perf_counter()-start)*1000,3))
    results.append(dict(id=row['id'],kind=row['kind'],methods=methods))
out.write_text(json.dumps(results,indent=2)+'\n')
