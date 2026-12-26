"""Fixed relative-detail experiment; no public API or inferred blur cause."""
from hashlib import sha256
import json,math,sys,tempfile,time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from blindsight import extract,compare_images

HERE=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:3])
frozen=json.loads((HERE/"freeze.json").read_text())["cases"]
sha=lambda b:sha256(b).hexdigest()
cv2.setNumThreads(1)

def read(path,expected,raw_expected,box,roi_expected):
    assert sha(path.read_bytes())==expected
    with Image.open(path) as i:a=np.asarray(i.convert("RGB"))
    assert sha(a.tobytes())==raw_expected
    l,t,r,b=box;roi=a[t:b,l:r]
    assert sha(roi.tobytes())==roi_expected
    return roi.copy()

def gray(rgb):return cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY).astype(np.float32)
def interior(a):return a[8:-8,8:-8]
def gauss(a,sigma):return cv2.GaussianBlur(a,(0,0),sigma)
def energy(a):
    dx=cv2.Sobel(a,cv2.CV_32F,1,0,ksize=3,scale=.125)
    dy=cv2.Sobel(a,cv2.CV_32F,0,1,ksize=3,scale=.125)
    return dx*dx+dy*dy
def ratio_direction(a,b,threshold=1.2):
    if a>b*threshold and a>0:return "A"
    if b>a*threshold and b>0:return "B"
    return "abstain"

def gate(a,b):
    if a.shape!=b.shape or min(interior(a).shape)<112 or max(interior(a).shape)>512:
        return False,{"reason":"dimensions"}
    ca,cb=interior(gauss(a,3)),interior(gauss(b,3))
    sa,sb=float(ca.std()),float(cb.std())
    ma,mb=float(ca.mean()),float(cb.mean())
    corr=float(np.mean((ca-ma)*(cb-mb))/max(sa*sb,1e-9))
    info={"coarse_std":[sa,sb],"coarse_means":[ma,mb],"coarse_corr":corr,"noise_check_available":False}
    if min(sa,sb)<4:return False,info|{"reason":"insufficient-coarse-texture"}
    if corr<.94:return False,info|{"reason":"weak-coarse-correspondence"}
    if not .65<=sa/sb<=1.5 or abs(ma-mb)>32:return False,info|{"reason":"photometric-incompatibility"}
    fl=(interior(energy(gauss(a,3)))<4)&(interior(energy(gauss(b,3)))<4)
    if int(fl.sum())>=256:
        na=float(np.median(interior(np.abs(a-gauss(a,.8)))[fl]))
        nb=float(np.median(interior(np.abs(b-gauss(b,.8)))[fl]))
        info|={"noise_check_available":True,"flat_support":int(fl.sum()),"flat_median_highpass":[na,nb]}
        if abs(na-nb)>1.5:return False,info|{"reason":"flat-highpass-incompatibility"}
    return True,info

def candidate(a,b,eligible):
    if not eligible:return "abstain",{"reason":"shared-gate"}
    ha,la=interior(energy(gauss(a,.6))),interior(energy(gauss(a,2)))
    hb,lb=interior(energy(gauss(b,.6))),interior(energy(gauss(b,2)))
    def score(h,l):return float(h.mean()/max(float(l.mean()),1e-12))
    sa,sb=score(ha,la),score(hb,lb)
    d=ratio_direction(sa,sb)
    votes=[]
    for y in range(0,ha.shape[0]-31,32):
      for x in range(0,ha.shape[1]-31,32):
        sl=np.s_[y:y+32,x:x+32]
        if min(float(la[sl].mean()),float(lb[sl].mean()))<1:continue
        votes.append(ratio_direction(score(ha[sl],la[sl]),score(hb[sl],lb[sl]),1.15))
    agreed=sum(v==d for v in votes) if d!="abstain" else 0
    info={"scores":[sa,sb],"informative_tiles":len(votes),"agree_tiles":agreed,"tile_directions":votes}
    if d=="abstain":return d,info|{"reason":"global-ratio"}
    if len(votes)<4 or agreed/len(votes)<.75:return "abstain",info|{"reason":"insufficient-tile-agreement"}
    return d,info

def scalar(a):
    z=interior(a)
    lap=float(cv2.Laplacian(z,cv2.CV_32F,ksize=1).var())
    ten=float(energy(z).mean())
    br=float(((z[2:,2:]-z[2:,:-2])**2+(z[2:,2:]-z[:-2,2:])**2).mean())
    v=float(z.var())
    vals={"laplacian":lap,"tenengrad":ten,"brenner":br}
    vals.update({k+"-norm":s/max(v,1e-12) for k,s in list(vals.items())})
    return vals

rows=[]
with tempfile.TemporaryDirectory() as temp:
 for r in frozen:
    A=read(root/r["a_file"],r["a_sha256"],r["a_rgb_sha256"],r["a_box"],r["a_roi_sha256"])
    B=read(root/r["b_file"],r["b_sha256"],r["b_rgb_sha256"],r["b_box"],r["b_roi_sha256"])
    a,b=gray(A),gray(B)
    t=time.perf_counter()
    elig,info=gate(a,b);d,details=candidate(a,b,elig)
    elapsed=(time.perf_counter()-t)*1000
    va,vb=scalar(a),scalar(b)
    # Existing Structure runs on the exact same interior unresampled RGB crops.
    for x,s,v in ((A,"a",va),(B,"b",vb)):
        f=Path(temp)/(s+".png");Image.fromarray(interior(x)).save(f)
        desc=extract(str(f),modules=["stats","structure"])
        v["existing-edge-ratio"]=float(desc.get("structure").data["edge_ratio"])
    decisions={}
    for name in va:
        base=ratio_direction(va[name],vb[name])
        decisions[name]={"scores":[va[name],vb[name]],"raw":base,"shared_gated":base if elig else "abstain"}
    record={"id":r["id"],"kind":r["kind"],"family":r["family"],"source_kind":r["source_kind"],
            "expected":r["expected"],"gate":info|{"passed":elig},"candidate":details|{"direction":d,"milliseconds":elapsed},
            "methods":decisions}
    # Existing aligned-change reports conspicuous residual geometry only, never a sharpness direction.
    if r["kind"]=="controlled-blur":
        result=compare_images(str(root/r["a_file"]),str(root/r["b_file"]))
        record["existing_compare"]={"status":result["status"],"region_count":result.get("region_count"),"reason":result.get("reason")}
    rows.append(record)
    print(r["id"],r["expected"],d,info.get("reason"),flush=True)
out.write_text(json.dumps({"freeze_sha256":sha((HERE/"freeze.json").read_bytes()),"versions":{"opencv":cv2.__version__,"pillow":Image.__version__,"numpy":np.__version__},"rows":rows},indent=2)+"\n")
