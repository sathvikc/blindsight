"""Generate frozen page-outline cases. All actual source images stay outside Git."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import urllib.parse
import subprocess
from xml.etree import ElementTree
import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
cv2.setNumThreads(1)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def page(seed, style, tone):
    rng = np.random.default_rng(seed)
    a = np.empty((600, 430, 3), dtype=np.uint8)
    a[:] = tone
    lines = ["FIELD SAMPLE "+str(seed), "STANDARD CHECK "+str(seed%97)]
    if style != "sparse":
        lines += [f"ITEM {i+1:02d} VALUE {rng.integers(1000,9999)}" for i in range(8)]
    for i,line in enumerate(lines):
        y = 65+i*(49 if style!="sparse" else 80)
        cv2.putText(a,line,(24,y),cv2.FONT_HERSHEY_SIMPLEX,.67 if style!="sparse" else .87,(40,42,44),2,cv2.LINE_AA)
    if style=="table":
        for y in range(90,590,49):
            cv2.line(a,(18,y),(409,y),(75,75,75),1,cv2.LINE_AA)
        for x in (18,200,409):
            cv2.line(a,(x,90),(x,580),(75,75,75),1,cv2.LINE_AA)
    return a, lines

def quad(rng,w,h):
    # Four independently perturbed corners of a rotated rectangle; explicit correspondence.
    cx,cy=w/2+rng.uniform(-40,40),h/2+rng.uniform(-25,25)
    scale=rng.uniform(.63,.93)
    rw,rh=320*scale,230*scale
    pts=np.array([[-rw,-rh],[rw,-rh],[rw,rh],[-rw,rh]],np.float32)
    # 90deg variants exercise a cyclic corner permutation.
    theta=np.deg2rad(rng.uniform(-28,28)+(90 if rng.random()<.25 else 0))
    rot=np.array([[np.cos(theta),-np.sin(theta)],[np.sin(theta),np.cos(theta)]])
    pts=pts@rot.T+[cx,cy]; pts+=rng.uniform(-29,29,(4,2))
    return pts.astype(np.float32)

def tone_background(rng,w,h,low=False):
    y,x=np.indices((h,w))
    base=(rng.uniform(120,145) if low else rng.uniform(30,100))
    wave=base+14*np.sin(x/50+rng.random())+7*np.cos(y/30+rng.random())
    return np.uint8(np.clip(wave[:,:,None]+rng.normal(0,3,(h,w,3))+[3,0,-4],0,255))

def place(a,p,q):
    t=cv2.getPerspectiveTransform(np.array([[0,0],[p.shape[1]-1,0],[p.shape[1]-1,p.shape[0]-1],[0,p.shape[0]-1]],np.float32),q)
    warped=cv2.warpPerspective(p,t,(a.shape[1],a.shape[0]))
    mask=cv2.warpPerspective(np.full(p.shape[:2],255,np.uint8),t,(a.shape[1],a.shape[0]))
    alpha=mask.astype(np.float32)/255
    return np.uint8(warped* (alpha[...,None]>0) + a*(1-alpha[...,None]))

def synthetic(seed, kind):
    rng=np.random.default_rng(seed); w,h=(960,800)
    low=kind=="weak"
    a=tone_background(rng,w,h,low)
    p,lines=page(seed,["dense","sparse","table"][seed%3],(217+(seed%15),211+(seed%20),208+(seed%26)) if not low else (148,151,150))
    q=quad(rng,w,h)
    # Keep long and short sides plausible within the canvas.
    q[:,0]=np.clip(q[:,0],35,w-36);q[:,1]=np.clip(q[:,1],35,h-36)
    if kind in {"positive","shadow","weak"}:
        a=place(a,p,q)
        if kind=="shadow":
            yy,xx=np.indices(a.shape[:2]);shadow=1-.38*np.exp(-((xx-w*.7)**2+(yy-h*.45)**2)/(2*170**2))
            a=np.uint8(a*shadow[...,None])
        if seed%4==0:a=cv2.GaussianBlur(a,(5,5),.9)
        if seed%3==0:
            ok,j=cv2.imencode(".jpg",a,[cv2.IMWRITE_JPEG_QUALITY,62]);assert ok
            a=cv2.imdecode(j,cv2.IMREAD_COLOR)
        expected=[[float(x)/(w-1),float(y)/(h-1)] for x,y in q]
        return a,expected,lines
    if kind=="blank":
        p[:]=220;a=place(a,p,q)
    elif kind=="frame":
        cv2.polylines(a,[q.astype(np.int32)],True,(230,230,230),6,cv2.LINE_AA)
        cv2.putText(a,"EMPTY FRAME",(350,400),cv2.FONT_HERSHEY_SIMPLEX,.9,(235,235,235),2,cv2.LINE_AA)
    elif kind=="texture":
        p=np.uint8(rng.integers(10,250,(600,430,3)));a=place(a,p,q)
    elif kind=="partial":
        q[:,0]-=(q[:,0].min()+90);a=place(a,p,q)
    elif kind=="two":
        # Two distinct, similarly sized single sheets.
        q1=np.array([[65,100],[420,130],[408,655],[90,640]],np.float32)
        q2=np.array([[535,95],[880,125],[898,640],[540,662]],np.float32)
        a=place(place(a,p,q1),page(seed+19,"dense",(225,215,216))[0],q2)
    elif kind=="occluded":
        a=place(a,p,q); x,y=q[0].astype(int)
        cv2.circle(a,(x,y),65,(30,25,25),-1)
    return a,None,None

def fetch_sources(src):
    src.mkdir(parents=True,exist_ok=True)
    for r in json.loads((HERE/"sources.json").read_text()):
        dest=src/r["file"]
        if not dest.exists(): subprocess.run(["curl","-fsSL","--max-time","120","-o",str(dest),r["url"]],check=True)
        assert sha(dest)==r["sha256"],(r["id"],sha(dest))

def main():
    ap=argparse.ArgumentParser();ap.add_argument("sources",type=Path);ap.add_argument("output",type=Path);ap.add_argument("--fetch",action="store_true");args=ap.parse_args()
    src=args.sources;out=args.output;out.mkdir(parents=True,exist_ok=True)
    if args.fetch:fetch_sources(src)
    records=json.loads((HERE/"sources.json").read_text())
    rows=[]
    def record(id,split,kind,source,a,expected,lines=None):
        path=out/(id+".png")
        assert cv2.imwrite(str(path),a)
        row=dict(id=id,split=split,kind=kind,source=source,file=path.name,width=a.shape[1],height=a.shape[0],sha256=sha(path),quad=expected)
        if lines:row["printed_lines"]=lines
        rows.append(row)
    for split,base,n in [("dev",700,16),("confirm",1500,24)]:
        for i in range(n):
            seed=base+i; a,q,l=synthetic(seed,"positive")
            record(f"sheet-{seed}",split,"positive","generated",a,q,l)
        for i,kind in enumerate(["blank","frame","texture","partial","two","occluded"]*2):
            seed=base+100+i;a,q,l=synthetic(seed,kind);record(f"{kind}-{seed}",split,"negative","generated",a,q,l)
        for i,kind in enumerate(["shadow","weak"]*4):
            seed=base+200+i;a,q,l=synthetic(seed,kind);record(f"{kind}-{seed}",split,"challenge","generated",a,q,l)
    for r in records:
        assert sha(src/r["file"])==r["sha256"],r["id"]
        if r["id"]=="smartdoc":
            tar=tarfile.open(src/r["file"],"r:gz")
            video="sampleDataset/input_sample/background00/datasheet001.avi"
            annotation="sampleDataset/input_sample_groundtruth/background00_gt/datasheet001.gt.xml"
            vid=out/"datasheet001.avi"
            with tar.extractfile(video) as f,vid.open("wb") as dst:shutil.copyfileobj(f,dst)
            with tar.extractfile(annotation) as f: et=ElementTree.parse(f)
            cap=cv2.VideoCapture(str(vid))
            for index in [1,20,40,60,80,100,120,140,160,180,200]:
                cap.set(cv2.CAP_PROP_POS_FRAMES,index-1);ok,a=cap.read();assert ok
                f=et.find(f'.//frame[@index="{index}"]');assert f is not None and f.attrib["rejected"]=="false"
                points={p.attrib["name"]:[float(p.attrib["x"])/(a.shape[1]-1),float(p.attrib["y"])/(a.shape[0]-1)] for p in f.findall("point")}
                record(f"smartdoc-{index:03d}","confirm","positive","smartdoc-datasheet001",a,[points[k] for k in ["tl","tr","br","bl"]])
            cap.release();vid.unlink()
        else:
            # Preserve actual pixels modulo a declared bounded fixture resize.
            im=Image.open(src/r["file"]).convert("RGB");im.thumbnail((1400,1400),Image.Resampling.LANCZOS)
            a=np.asarray(im)[:,:,::-1].copy();record(r["id"],"confirm",r["kind"],r["id"],a,r.get("quad"))
    print(json.dumps(rows,indent=2)+"\n",end="")

if __name__=="__main__":main()
