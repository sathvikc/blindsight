"""Freeze exact source, intervention and paired ROI truth before measurement."""
from hashlib import sha256
from io import BytesIO
import json,sys
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

raw,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
HERE=Path(__file__).resolve().parent
sources=json.loads((HERE/"sources.json").read_text())["sources"]
sha=lambda b:sha256(b).hexdigest()
rows=[]
cv2.setNumThreads(1)

def rgbfile(name,arr):
    f=out/(name+".png");Image.fromarray(arr.astype(np.uint8)).save(f)
    return f

def row(id,source,kind,expected,A,B,box_a,box_b,operation,outside=None):
    af=rgbfile(id+"-a",A);bf=rgbfile(id+"-b",B)
    def roi(arr,box):l,t,r,b=box;return arr[t:b,l:r]
    ra,rb=roi(A,box_a),roi(B,box_b)
    assert ra.shape==rb.shape
    rows.append(dict(id=id,source=source["id"],family=source["family"],source_kind=source["kind"],kind=kind,expected=expected,operation=operation,
        a_file=af.name,b_file=bf.name,a_sha256=sha(af.read_bytes()),b_sha256=sha(bf.read_bytes()),
        a_rgb_sha256=sha(A.tobytes()),b_rgb_sha256=sha(B.tobytes()),a_roi_sha256=sha(ra.tobytes()),b_roi_sha256=sha(rb.tobytes()),
        a_box=list(box_a),b_box=list(box_b),roi_size=[ra.shape[1],ra.shape[0]],outside_unchanged=outside))

def read(s,resize=True):
    f=raw/s["file"];assert sha(f.read_bytes())==s["sha256"]
    with Image.open(f) as im:
        im=im.convert("RGB")
        if resize:im.thumbnail((768,768),Image.Resampling.LANCZOS)
        return np.asarray(im).copy()

masters=[]
transforms=("g1.2","g2.4","motion9","identical","offset20","contrast0.65","gamma1.35","jpeg30","noise7","down-up0.65","shift3","g2.4+noise7")
for i,s in enumerate(x for x in sources if x["kind"]!="native-camera"):
    M=read(s);h,w=M.shape[:2]
    size=min(256,h,w)//32*32;assert size>=128
    l=(w-size)//2;t=(h-size)//2;r=l+size;b=t+size;box=(l,t,r,b);roi=M[t:b,l:r].copy();masters.append((s,M,box))
    rng=np.random.default_rng(20000+i)
    noise=rng.normal(0,7,roi.shape).astype(np.float32)
    blur12=cv2.GaussianBlur(M,(0,0),1.2)[t:b,l:r]
    blur24=cv2.GaussianBlur(M,(0,0),2.4)[t:b,l:r]
    kernel=np.zeros((9,9),np.float32);kernel[4,:]=1/9
    motion=cv2.filter2D(M,-1,kernel)[t:b,l:r]
    def as8(x):return np.clip(np.rint(x),0,255).astype(np.uint8)
    buf=BytesIO();Image.fromarray(roi).save(buf,format="JPEG",quality=30)
    with Image.open(BytesIO(buf.getvalue())) as im:jpeg=np.asarray(im.convert("RGB")).copy()
    gain=(roi.astype(np.float32)-roi.mean())*.65+roi.mean()
    small=cv2.resize(roi,(round(size*.65),round(size*.65)),interpolation=cv2.INTER_AREA)
    resized=cv2.resize(small,(size,size),interpolation=cv2.INTER_LINEAR)
    shifted=cv2.warpAffine(roi,np.float32([[1,0,3],[0,1,0]]),(size,size),flags=cv2.INTER_NEAREST,borderMode=cv2.BORDER_REFLECT_101)
    derived=[blur12,blur24,motion,roi,as8(roi.astype(np.float32)+20),as8(gain),
       as8(255*(roi.astype(np.float32)/255)**1.35),jpeg,as8(roi.astype(np.float32)+noise),resized,shifted,as8(blur24.astype(np.float32)+noise)]
    for j,(name,change) in enumerate(zip(transforms,derived)):
        D=M.copy();D[t:b,l:r]=change
        mask=np.ones((h,w),bool);mask[t:b,l:r]=False
        outside=bool(np.array_equal(M[mask],D[mask]));assert outside
        reverse=(i+j)%2==1
        A,B=(D,M) if reverse else (M,D)
        kind="controlled-blur" if j<3 else "confound"
        expected=("B" if reverse else "A") if j<3 else "abstain"
        row(s["id"]+"-"+name,s,kind,expected,A,B,box,box,
            {"name":name,"intervention_side":"A" if reverse else "B","master_source_sha256":s["sha256"]},outside)

control=dict(id="literal",family="literal",kind="control")
flat=np.full((256,256,3),128,np.uint8)
ramp=np.repeat(np.tile(np.arange(256,dtype=np.uint8),(256,1))[:,:,None],3,axis=2)
box=(0,0,256,256)
for id,a in (("flat",flat),("ramp",ramp)):
    b=cv2.GaussianBlur(a,(0,0),2.4)
    row(id,control,"unidentifiable","abstain",a,b,box,box,{"name":"uninformative-local-blur"})
# Equal sized unrelated centers; caller has no witnessed shared correspondence.
s1,A,b1=masters[0];s2,B,b2=masters[-1]
n=min(b1[2]-b1[0],b2[2]-b2[0])
a=(b1[0],b1[1],b1[0]+n,b1[1]+n);b=(b2[0],b2[1],b2[0]+n,b2[1]+n)
row("unrelated",control,"unidentifiable","abstain",A,B,a,b,{"name":"unrelated-equal-roi","sources":[s1['id'],s2['id']]})

# Author-described native camera comparison. Independently observed equal scale
# and approximate (-40,-35) translation from enlarged source preview, no warp.
a=next(s for s in sources if s["id"]=="native-soft-off")
b=next(s for s in sources if s["id"]=="native-soft-max")
A,B=read(a,False),read(b,False)
assert A.shape==B.shape==(2000,3000,3)
for i,(cx,cy) in enumerate(((1400,1000),(1070,280))):
    box_a=(cx-128,cy-128,cx+128,cy+128)
    box_b=tuple(v+(-40 if j%2==0 else -35) for j,v in enumerate(box_a))
    row("native-rose-"+str(i+1),a,"native-optical-setting","A",A,B,box_a,box_b,
        {"name":"author-softness-setting-off-vs-max","source_b_sha256":b["sha256"],
         "manual_offset":[-40,-35],"native_truth_limit":"author setting order, not calibrated per-ROI focus or exact subpixel alignment"})
(HERE/"freeze.json").write_text(json.dumps({"cases":rows},indent=2)+"\n")
print(len(rows),"pairs",sum(r["kind"]=="controlled-blur" for r in rows),"controlled,",
      sum(r["kind"]=="confound" for r in rows),"confounds")
