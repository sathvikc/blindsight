"""Research-only bounded 2D moving local RGB witnesses."""
from __future__ import annotations
from collections import defaultdict
import numpy as np
import cv2
from blindsight.viewport_overlap import _edges,_pixel_stats,_screen_fixed
MAX_PATCH_PEAKS=32
MAX_OFFSETS=32
MAX_SAMPLES=24

def overlap(h,w,dx,dy):
    ax,bx=max(0,dx),max(0,-dx)
    ay,by=max(0,dy),max(0,-dy)
    ow,oh=w-abs(dx),h-abs(dy)
    return [ax,ay,ax+ow,ay+oh],[bx,by,bx+ow,by+oh]

def feasible(h,w,dx,dy):
    return bool((dx or dy) and w-abs(dx)>=max(128,round(.28*w)) and h-abs(dy)>=max(128,round(.28*h)))

def propose(a,b,ga,gb):
    h,w=ga.shape;votes=defaultdict(int);patches=repeat=0
    for sign,src,dst,gs,gd in ((1,b,a,gb,ga),(-1,a,b,ga,gb)):
        for row in range(6):
            ylo,yhi=row*h//6,(row+1)*h//6
            ph=min(64,yhi-ylo-2)
            if ph<32:continue
            for col in range(4):
                xlo,xhi=col*w//4,(col+1)*w//4
                pw=min(80,xhi-xlo-2)
                if pw<32:continue
                ranked=[]
                # Pick the most informative patch from a small, deterministic
                # grid in this source cell, not the nearest target match.
                for y in range(ylo,max(ylo+1,yhi-ph+1),24):
                    for x in range(xlo,max(xlo+1,xhi-pw+1),32):
                        patch=gs[y:y+ph,x:x+pw]
                        edges=_edges(patch)
                        if edges>=24 and float(patch.std())>=6:
                            ranked.append((edges,-y,-x))
                if not ranked:continue
                _,ny,nx=max(ranked);y,x=-ny,-nx
                if _screen_fixed(src[y:y+ph,x:x+pw],dst[y:y+ph,x:x+pw]):continue
                patches+=1
                scores=cv2.matchTemplate(gd,gs[y:y+ph,x:x+pw],cv2.TM_CCOEFF_NORMED)
                peaks=np.argwhere(np.isfinite(scores)&(scores>=.97)&(scores>=cv2.dilate(scores,np.ones((3,3),np.uint8))))
                if len(peaks)>MAX_PATCH_PEAKS:
                    repeat+=1;continue
                for yy,xx in peaks:
                    dx,dy=sign*(int(xx)-x),sign*(int(yy)-y)
                    if feasible(h,w,dx,dy):votes[(dx,dy)]+=1
    return {d:n for d,n in votes.items() if n>=2},patches,repeat

def verify(a,b,ga,gb,dx,dy):
    h,w=ga.shape
    first,second=overlap(h,w,dx,dy)
    ax,ay,A,B=first;bx,by,_,_=second
    ow,oh=A-ax,B-ay
    eligible=excluded=informative=matches=area=0
    errors=[];samples=[];rows=set();cols=set()
    for y in range(0,oh,32):
        th=min(32,oh-y)
        if th<16:continue
        for x in range(0,ow,64):
            tw=min(64,ow-x)
            if tw<16:continue
            ya,yb,xa,xb=ay+y,by+y,ax+x,bx+x
            p=ga[ya:ya+th,xa:xa+tw];q=gb[yb:yb+th,xb:xb+tw]
            if not ((float(p.std())>=8 and _edges(p)>=12) or (float(q.std())>=8 and _edges(q)>=12)):continue
            informative+=1
            ap=a[ya:ya+th,xa:xa+tw];bp=b[yb:yb+th,xb:xb+tw]
            if _screen_fixed(ap,b[ya:ya+th,xa:xa+tw]) or _screen_fixed(bp,a[yb:yb+th,xb:xb+tw]):
                excluded+=1;continue
            eligible+=1;mean,fraction=_pixel_stats(ap,bp,24)
            if mean>3 or fraction>.015:continue
            matches+=1;area+=tw*th;errors.append(mean);rows.add(y);cols.add(x)
            if len(samples)<MAX_SAMPLES:
                samples.append(dict(first=[xa,ya,xa+tw,ya+th],second=[xb,yb,xb+tw,yb+th],mean_rgb_error=mean,fraction_error_gt24=fraction))
    fraction=matches/max(1,eligible);area_fraction=area/(ow*oh)
    supported=(matches>=8 and fraction>=.8 and area_fraction>=.035 and len(rows)>=3 and len(cols)>=2
               and max(rows,default=0)-min(rows,default=0)>=.35*oh
               and max(cols,default=0)-min(cols,default=0)>=.35*ow)
    return dict(offset=[dx,dy],first_overlap=first,second_overlap=second,supported=bool(supported),
                matched_tiles=matches,eligible_tiles=eligible,excluded_fixed_tiles=excluded,informative_tiles=informative,
                matched_area=area,matched_overlap_fraction=area_fraction,
                mean_matched_tile_error=float(np.mean(errors)) if errors else None,sample_tiles=samples)

def decide(a,b,ga,gb,offsets,*,cap=MAX_OFFSETS):
    if len(offsets)>cap:return {'status':'abstain','reason':'candidate_cap','candidate_count':len(offsets)}
    if not offsets:return {'status':'abstain','reason':'no_candidate','candidate_count':0}
    results=[verify(a,b,ga,gb,*d) for d in sorted(offsets)]
    accepted=[v for v in results if v['supported']]
    if not accepted:return {'status':'abstain','reason':'insufficient_moving_evidence','candidate_count':len(offsets)}
    if any(max(v['offset'][i] for v in accepted)-min(v['offset'][i] for v in accepted)>1 for i in (0,1)):
        return {'status':'abstain','reason':'ambiguous_offsets','candidate_count':len(offsets),'competing_offsets':[v['offset'] for v in accepted]}
    best=min(accepted,key=lambda v:(v['mean_matched_tile_error'],-v['matched_area'],v['offset']))
    return {'status':'aligned',**best,'candidate_count':len(offsets)}

def search(a,b):
    if a.shape!=b.shape:return {'status':'abstain','reason':'different_dimensions'}
    if np.array_equal(a,b):return {'status':'identical_raster','reason':'no_displacement_claim'}
    ga=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY);gb=cv2.cvtColor(b,cv2.COLOR_RGB2GRAY)
    votes,patches,repeat=propose(a,b,ga,gb)
    out=decide(a,b,ga,gb,votes)
    if out['status']=='aligned':out['proposal_votes']=votes[tuple(out['offset'])]
    return {**out,'patch_count':patches,'repetitive_patches':repeat}
