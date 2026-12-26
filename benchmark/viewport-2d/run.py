"""Evaluate frozen real browser pairs and strong proposal baselines."""
from __future__ import annotations
from collections import Counter,defaultdict
import hashlib,json,math,sys,time
from pathlib import Path
from statistics import median
import cv2
import numpy as np
from PIL import Image
from blindsight import measure_viewport_overlap
from blindsight.viewport_overlap import _search as vertical_search
from candidate import search,decide,feasible,overlap
HERE=Path(__file__).resolve().parent
ASSETS,OUT=map(Path,sys.argv[1:3]);OUT.mkdir(parents=True,exist_ok=True)
cv2.setNumThreads(1);cv2.setRNGSeed(72803);cv2.ocl.setUseOpenCL(False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rgb(p):
    with Image.open(p) as im:return np.asarray(im.convert('RGB')).copy()
def gray(a):return cv2.cvtColor(a,cv2.COLOR_RGB2GRAY)
def phase_peaks(ga,gb):
    h,w=ga.shape;shape=(2*h,2*w);out={}
    # Zero-padded phase proposals avoid circular displacement aliasing.
    # Use ordinary centered intensity and an independent high-pass representation.
    for aa,bb in ((ga.astype(np.float32),gb.astype(np.float32)),
                  (cv2.Laplacian(ga,cv2.CV_32F),cv2.Laplacian(gb,cv2.CV_32F))):
        aa=aa-aa.mean();bb=bb-bb.mean()
        A=np.fft.rfft2(aa,s=shape,axes=(0,1));B=np.fft.rfft2(bb,s=shape,axes=(0,1))
        z=A*B.conj();mag=np.abs(z);z=np.divide(z,mag,out=np.zeros_like(z),where=mag>1e-12)
        corr=np.fft.irfft2(z,s=shape,axes=(0,1)).real
        dy=np.arange(shape[0]);dy=np.where(dy<h,dy,dy-shape[0])
        dx=np.arange(shape[1]);dx=np.where(dx<w,dx,dx-shape[1])
        valid=(abs(dx)[None,:]<=w-max(128,round(.28*w)))&(abs(dy)[:,None]<=h-max(128,round(.28*h)))
        valid[0,0]=False
        score=np.where(valid,corr,-np.inf)
        for _ in range(12):
            y,x=np.unravel_index(int(score.argmax()),score.shape)
            v=float(score[y,x])
            if not math.isfinite(v):break
            key=(int(dx[x]),int(dy[y]));out[key]=max(out.get(key,-np.inf),v)
            # Distinct local maxima, including wrap-near origin.
            for iy in range(y-2,y+3):
                for ix in range(x-2,x+3):score[iy%shape[0],ix%shape[1]]=-np.inf
    return out

def sift_peaks(ga,gb):
    h,w=ga.shape
    sift=cv2.SIFT_create(nfeatures=2200)
    ka,da=sift.detectAndCompute(ga,None);kb,db=sift.detectAndCompute(gb,None)
    if da is None or db is None or len(db)<2:return {}
    matcher=cv2.BFMatcher(cv2.NORM_L2)
    reverse={m.queryIdx:m.trainIdx for m in matcher.match(db,da)}
    matches=matcher.knnMatch(da,db,k=2);vote=Counter()
    for pair in matches:
        if len(pair)!=2:continue
        m,n=pair
        if m.distance>=.75*n.distance or reverse.get(m.trainIdx)!=m.queryIdx:continue
        px,py=ka[m.queryIdx].pt;qx,qy=kb[m.trainIdx].pt
        dx,dy=round(px-qx),round(py-qy)
        if feasible(h,w,dx,dy):vote[(dx,dy)]+=1
    # Include a bounded neighborhood of the strongest translational votes so
    # subpixel SIFT localization does not create an artificial weaker baseline.
    out={}
    for (dx,dy),n in vote.most_common(8):
        if n<2:continue
        for y in range(dy-1,dy+2):
            for x in range(dx-1,dx+2):
                if feasible(h,w,x,y):out[(x,y)]=max(out.get((x,y),0),n)
    return out

def baseline(a,b):
    if a.shape!=b.shape:return ({'status':'abstain','reason':'different_dimensions'},)*3+(None,)
    if np.array_equal(a,b):return ({'status':'identical_raster','reason':'no_displacement_claim'},)*3+(None,)
    ga,gb=gray(a),gray(b)
    h,w=ga.shape
    (sx,sy),response=cv2.phaseCorrelate(gb.astype(np.float32),ga.astype(np.float32))
    raw=[round(sx),round(sy)]
    pg=phase_peaks(ga,gb);sg=sift_peaks(ga,gb)
    phase=decide(a,b,ga,gb,pg,cap=64)
    # Keep every strong SIFT hypothesis, up to 64; rank by votes, then coordinates.
    sd=dict(sorted(sg.items(),key=lambda t:(-t[1],t[0]))[:64])
    sv=decide(a,b,ga,gb,sd,cap=64)
    # Union cap is larger than candidate. Prefer strongest SIFT and phase
    # proposals interleaved; this never uses truth to rank proposals.
    pp=sorted(pg,key=lambda p:(-pg[p],p));ss=sorted(sg,key=lambda p:(-sg[p],p))
    union={}
    for i in range(max(len(pp),len(ss))):
        for group in (pp,ss):
            if i<len(group) and len(union)<64:union[group[i]]=1
    uv=decide(a,b,ga,gb,union,cap=64)
    return phase,sv,uv,{'offset':raw,'response':float(response)}

def old2d(r,shape,transpose=False):
    if r['status']!='aligned':return {k:v for k,v in r.items() if k in ('status','reason','candidate_count')}
    offset=[r['offset'],0] if transpose else [0,r['offset']]
    first,second=overlap(*shape,*offset)
    return {'status':'aligned','offset':offset,'first_overlap':first,'second_overlap':second,'matched_tiles':r.get('matched_tiles')}
def label(pair,r):
    if pair['expected']=='aligned':
        if r['status']=='aligned':
            return 'exact' if r['offset']==pair['offset'] and r['first_overlap']==pair['first_overlap'] and r['second_overlap']==pair['second_overlap'] else 'wrong'
        return 'abstain'
    if r['status']=='aligned':return 'false_alignment'
    if pair['expected']=='identical':return 'exact_identity' if r['status']=='identical_raster' else 'abstain'
    return 'refused'
manifest=json.loads((HERE/'freeze.json').read_text())
assert manifest['capture_script_sha256']==sha(HERE/'capture.py') and manifest['source_manifest_sha256']==sha(HERE/'sources.json')
for p,v in manifest['captures'].items():assert sha(ASSETS/p)==v['sha256']
records=[];times=defaultdict(list)
for pair in manifest['pairs']:
    pa,pb=ASSETS/pair['first'],ASSETS/pair['second'];a,b=rgb(pa),rgb(pb)
    start=time.monotonic();c=search(a,b);times['candidate'].append(time.monotonic()-start)
    start=time.monotonic();v=old2d(measure_viewport_overlap(pa,pb),a.shape[:2]);times['vertical_public_including_decode'].append(time.monotonic()-start)
    x=old2d(vertical_search(np.ascontiguousarray(a.transpose(1,0,2)),np.ascontiguousarray(b.transpose(1,0,2))),a.shape[:2],True) if a.shape==b.shape else {'status':'abstain','reason':'different_dimensions'}
    start=time.monotonic();p,s,u,raw=baseline(a,b);times['phase_sift_and_union'].append(time.monotonic()-start)
    results={'candidate':c,'vertical':v,'transposed_vertical':x,'phase_verified':p,'sift_verified':s,'union_verified':u}
    scores={k:label(pair,r) for k,r in results.items()}
    row={**pair,'results':results,'scores':scores,'raw_phase':raw}
    records.append(row)
    print(pair['id'],pair['source'],pair['kind'],pair['offset'],scores,c.get('reason'),flush=True)
summary={}
for k in records[0]['scores']:
    total=Counter(p['scores'][k] for p in records)
    families={s:dict(Counter(p['scores'][k] for p in records if p['source']==s and p['expected']=='aligned')) for s in manifest['layouts']}
    kinds={s:dict(Counter(p['scores'][k] for p in records if p['kind']==s)) for s in sorted({p['kind'] for p in records})}
    summary[k]={'total':dict(total),'moving_by_source':families,'by_kind':kinds}
(OUT/'results.json').write_text(json.dumps(records,indent=2)+'\n')
(OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
(OUT/'timings.json').write_text(json.dumps({k:{'median_s':median(v),'maximum_s':max(v),'n':len(v)} for k,v in times.items()},indent=2)+'\n')
print(json.dumps({k:v['total'] for k,v in summary.items()},indent=2))
