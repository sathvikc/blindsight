"""Small repeated bright-background outlined geometry and local ink evidence.

Not a control/answer classifier. No inference of selection, text or intent.
"""
from __future__ import annotations

import math
from collections import defaultdict
from bisect import bisect_left, bisect_right

import numpy as np

from ..context import ImageContext, ModuleUnavailable

NAME = "control_marks"
TITLE = "Control-like marks"
try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

_MIN_SIDE = 8
_MAX_SIDE = 64
_MAX_CONTOURS = 16000
_MAX_RAW_PROPOSALS = 6000
_MAX_STRIPS = 1200
_MAX_STRIP_CHECKS = 30000
_MAX_VALID_PROPOSALS = 512
_MAX_RESULTS = 160
_MIN_COLUMN_MEMBERS = 3
_MIN_RING_SUPPORT = .70
_MIN_STEP = 24


def _overlap(a, b):
    x,y,w,h=a;u,v,p,q=b
    i=max(0,min(x+w,u+p)-max(x,u))*max(0,min(y+h,v+q)-max(y,v))
    return i/max(1,w*h+p*q-i)


def _geometry(box, mask, gray):
    x,y,w,h=box
    ih,iw=gray.shape
    if not _MIN_SIDE<=w<=_MAX_SIDE or not _MIN_SIDE<=h<=_MAX_SIDE or not .78<=w/h<=1.28:
        return None
    s=min(w,h);pad=max(3,round(.41*s))
    if x-pad<0 or y-pad<0 or x+w+pad>iw or y+h+pad>ih:return None
    region=gray[y-pad:y+h+pad,x-pad:x+w+pad]
    outer=np.ones(region.shape,bool);outer[pad:pad+h,pad:pad+w]=False
    bg=float(np.percentile(region[outer],75))
    if bg<160:return None
    tol=max(1,min(2,round(.055*s)))
    def hits(xs,ys,axis=None):
        xs=np.rint(xs).astype(int);ys=np.rint(ys).astype(int)
        vals=[]
        for d in range(-tol,tol+1):
            xx=xs+d if axis!='y' else xs
            yy=ys+d if axis!='x' else ys
            vals.append(gray[yy,xx]<bg-_MIN_STEP)
        return np.any(vals,axis=0)
    # Witness edges centrally, avoiding rounded corners. Offsets perpendicular to each edge.
    xx=x+np.linspace(.10,.90,12)*(w-1);yy=y+np.linspace(.10,.90,12)*(h-1)
    sides=[hits(xx,np.full(12,y),axis='y'),hits(xx,np.full(12,y+h-1),axis='y'),
           hits(np.full(12,x),yy,axis='x'),hits(np.full(12,x+w-1),yy,axis='x')]
    counts=[int(v.sum()) for v in sides]
    square=min(counts)>=9
    theta=np.arange(32)*2*np.pi/32
    cx=x+(w-1)/2;cy=y+(h-1)/2
    rs=[]
    for d in range(-tol,tol+1):
        xs=np.rint(cx+((w-1)/2+d)*np.cos(theta)).astype(int)
        ys=np.rint(cy+((h-1)/2+d)*np.sin(theta)).astype(int)
        rs.append(gray[ys,xs]<bg-_MIN_STEP)
    ring=np.any(rs,axis=0)
    sectors=[int(v.sum()) for v in np.split(ring,4)]
    circle=ring.sum()>=28 and min(sectors)>=6 and .87<=w/h<=1.15
    if not square and not circle:return None
    # A genuine square has dark corners; a tangent circular witness does not.
    corner=[]
    for px,py in [(x,y),(x+w-1,y),(x+w-1,y+h-1),(x,y+h-1)]:
        z=gray[max(0,py-tol):py+tol+1,max(0,px-tol):px+tol+1]
        corner.append(bool(np.min(z)<bg-_MIN_STEP))
    if square and sum(corner)==4:
        kind='square';support=counts;quality=min(counts)/12+.15*sum(corner)/4
    elif circle:
        kind='circle';support=sectors;quality=min(sectors)/8+.15*(4-sum(corner))/4
    else:return None
    # Validate the outer perimeter, not an inscribed box in a thick glyph.
    # All four near-corner neighbourhoods must support a square; a line
    # continuing along the edge beyond a corner is evidence of a shared grid.
    if kind=='square':
        near=max(1,round(.06*s))
        def dark_at(yy,xx):return gray[yy,xx]<bg-_MIN_STEP
        close=[]
        for px,py in [(x,y),(x+w-1,y),(x+w-1,y+h-1),(x,y+h-1)]:
            close.append(np.any(dark_at(slice(py-near,py+near+1),slice(px-near,px+near+1))))
        if not all(close):return None
        extension=max(3,round(.30*s)); skip=max(2,round(.12*s))
        for px,py,dx,dy in [(x,y,-1,0),(x,y,0,-1),(x+w-1,y,1,0),(x+w-1,y,0,-1),
                            (x+w-1,y+h-1,1,0),(x+w-1,y+h-1,0,1),(x,y+h-1,-1,0),(x,y+h-1,0,1)]:
            ts=np.arange(skip,extension+1)
            hits_ext=[]
            for k in range(-near,near+1):
                xx=px+dx*ts+(k if dy else 0)
                yy=py+dy*ts+(k if dx else 0)
                hits_ext.append(dark_at(yy,xx))
            if np.mean(np.any(hits_ext,axis=0))>=.80:return None
        # A proposed edge should align with the exterior, not be buried inside
        # a stroke or an adjacent outlined cell. Inspect strips just outside.
        d=max(2,round(.14*s)); xxs=np.rint(x+np.linspace(.20,.80,12)*(w-1)).astype(int)
        yys=np.rint(y+np.linspace(.20,.80,12)*(h-1)).astype(int)
        outside=[dark_at(y-d,xxs),dark_at(y+h-1+d,xxs),dark_at(yys,x-d),dark_at(yys,x+w-1+d)]
        if sum(np.mean(a)>.20 for a in outside)>=2:return None
    if kind=='circle':
        # A rotated square can satisfy coarse ring samples; its outer
        # radius still varies substantially with angle. Measure the farthest
        # dark sample on 64 rays, allowing finite-pixel error at small scales.
        angles=np.arange(64)*2*np.pi/64
        radii=np.linspace(.60,1.32,37)
        rx=np.rint(cx+radii[:,None]*((w-1)/2)*np.cos(angles)).astype(int)
        ry=np.rint(cy+radii[:,None]*((h-1)/2)*np.sin(angles)).astype(int)
        radial=np.max(np.where(gray[ry,rx]<bg-_MIN_STEP,radii[:,None],0),axis=0)
        if np.percentile(radial,90)-np.percentile(radial,10)>max(.17,3.4/s):return None
        delta=max(2,round(s*.16))
        xx=np.rint(cx+((w-1)/2+delta)*np.cos(theta)).astype(int)
        yy=np.rint(cy+((h-1)/2+delta)*np.sin(theta)).astype(int)
        if np.mean(gray[yy,xx]<bg-_MIN_STEP)>.16:return None
    # An embedded text glyph usually has ink immediately beside it. A marked
    # box may have one protruding stroke, so use full-strip occupancy rather
    # than requiring an absolutely clean halo.
    gap=max(2,round(s*.40))
    if x-gap<0 or x+w+gap>iw:return None
    left=gray[y:y+h,x-gap:x];right=gray[y:y+h,x+w:x+w+gap]
    if np.mean(left<bg-_MIN_STEP)>.10:return None
    right_fraction=float(np.mean(right<bg-_MIN_STEP))
    if right_fraction>.12 and (kind!='square' or right_fraction>.30):return None
    # Interior bounded away from outline. Circle uses a disk, square a rectangle.
    patch=gray[y:y+h,x:x+w]
    rows,cols=np.indices((h,w))
    if kind=='square':
        interior=(rows>=max(1,round(h*.22)))&(rows<h-max(1,round(h*.22)))&(cols>=max(1,round(w*.22)))&(cols<w-max(1,round(w*.22)))
    else:interior=((cols-(w-1)/2)/(w*.29))**2+((rows-(h-1)/2)/(h*.29))**2<=1
    bg_region=interior if kind=='square' else (((cols-(w-1)/2)/(w*.36))**2+((rows-(h-1)/2)/(h*.36))**2<=1)
    pixels=patch[interior]
    if pixels.size<9:return None
    inner_bg=float(np.percentile(patch[bg_region],85))
    ink=interior&(patch.astype(np.float32)<inner_bg-_MIN_STEP)
    count=int(ink.sum());total=int(interior.sum());frac=count/total
    if count:
        rr,cc=np.nonzero(ink);extent=max((rr.max()-rr.min()+1)/h,(cc.max()-cc.min()+1)/w)
    else:extent=0.
    if inner_bg<bg-38:
        state='ambiguous'
    elif frac<=.035:
        state='empty'
    elif frac>=.11 and extent>=.23:
        state='marked'
    else:state='ambiguous'
    if right_fraction>.12:
        # Only one connected protruding stroke from interior ink can explain
        # a nonquiet right strip; adjacent printed glyphs normally do not.
        if state!='marked' or sum(corner)<3:return None
        extended=(gray[y:y+h,x:x+w+gap]<bg-_MIN_STEP).astype(np.uint8)
        _,labs=cv2.connectedComponents(extended,connectivity=8)
        indices=set(int(i) for i in np.unique(labs[:,:w][ink]) if i>0)
        outside=labs[:,w:];vals=outside[outside>0]
        if not vals.size or sum(int(i) in indices for i in vals)/len(vals)<.82:return None
    # Document-like adjacent strokes, not OCR: at least two separated
    # runs of dark columns beyond the quiet gap. Group supports blanks too.
    a=x+w+gap;b=min(iw,x+w+max(4*w,24))
    ya=max(0,y-round(.2*h));yb=min(ih,y+h+round(.2*h))
    side=gray[ya:yb,a:b]
    if side.size:
        occupied=np.sum(side<bg-_MIN_STEP,axis=0)>=max(1,round(h*.09))
        runs=int(np.count_nonzero(occupied&~np.r_[False,occupied[:-1]]))
        density=float(np.mean(side<bg-_MIN_STEP))
    else:runs=0;density=0.
    return {'pixel_box':box,'kind':kind,'state':state,'support':support,'quality':quality,
            'adjacent':runs>=2 and .015<=density<=.54,'adjacent_runs':runs,
            'interior_pixels':total,'interior_ink_pixels':count,'interior_background_luma':round(inner_bg,2),'surround_background_luma':round(bg,2)}


def _preflight(boxes, gray):
    """Necessary upper-bound witness check, never accepts a shape.

    The true local background is <=255. Every later dark sample is thus
    also dark under <231. Use exactly the later sample coordinates and
    tolerances; reject only when neither shape can satisfy its witness.
    Small batches bound array allocations independently of proposal count.
    """
    if not boxes:
        return []
    ih, iw = gray.shape
    result = []
    for k in range(0, len(boxes), 256):
        a = np.asarray(boxes[k:k+256], dtype=np.int32)
        x,y,w,h = a.T
        side = np.minimum(w,h)
        pad = np.maximum(3,np.rint(.41*side).astype(int))
        okay = (x-pad>=0)&(y-pad>=0)&(x+w+pad<=iw)&(y+h+pad<=ih)
        if not np.any(okay):
            continue
        a = a[okay]
        x,y,w,h = a.T
        tol = np.maximum(1,np.minimum(2,np.rint(.055*np.minimum(w,h)).astype(int)))
        offsets = np.arange(-2,3)[None,:,None]
        live = np.abs(offsets)<=tol[:,None,None]
        def sample(xx,yy):
            return (gray[yy,xx]<255-_MIN_STEP)&live
        def side_hits(xx,yy,vertical):
            xx = np.rint(xx).astype(int)[:,None,:]
            yy = np.rint(yy).astype(int)[:,None,:]
            z = sample(xx if vertical else xx+offsets,yy+offsets if vertical else yy)
            return np.count_nonzero(np.any(z,axis=1),axis=1)>=9
        xx = x[:,None]+np.linspace(.10,.90,12)*(w[:,None]-1)
        yy = y[:,None]+np.linspace(.10,.90,12)*(h[:,None]-1)
        square = (side_hits(xx,np.broadcast_to(y[:,None],xx.shape),True)
                  &side_hits(xx,np.broadcast_to((y+h-1)[:,None],xx.shape),True)
                  &side_hits(np.broadcast_to(x[:,None],yy.shape),yy,False)
                  &side_hits(np.broadcast_to((x+w-1)[:,None],yy.shape),yy,False))
        th = np.arange(32)*2*np.pi/32
        cx=x+(w-1)/2;cy=y+(h-1)/2
        rx_radius=(w[:,None,None]-1)/2+offsets
        ry_radius=(h[:,None,None]-1)/2+offsets
        rx=np.rint(cx[:,None,None]+rx_radius*np.cos(th)).astype(int)
        ry=np.rint(cy[:,None,None]+ry_radius*np.sin(th)).astype(int)
        ring=np.any(sample(rx,ry),axis=1)
        circle=(ring.sum(axis=1)>=28)&(ring.reshape((-1,4,8)).sum(axis=2).min(axis=1)>=6)&(w/h>=.87)&(w/h<=1.15)
        # Match the exact small corner tolerance for the square branch.
        if np.any(square):
            near=np.arange(-2,3)
            valid=(np.abs(near[None,:,None])<=tol[:,None,None])&(np.abs(near[None,None,:])<=tol[:,None,None])
            for px,py in ((x,y),(x+w-1,y),(x+w-1,y+h-1),(x,y+h-1)):
                z=(gray[py[:,None,None]+near[None,:,None],px[:,None,None]+near[None,None,:]]<255-_MIN_STEP)&valid
                square &= np.any(z,axis=(1,2))
        result.extend(tuple(map(int,b)) for b in a[square|circle])
    return result


def _proposals(mask, gray):
    contours,hierarchy=cv2.findContours(mask,cv2.RETR_TREE,cv2.CHAIN_APPROX_SIMPLE)
    if len(contours)>_MAX_CONTOURS:return None
    raw=set();expanded=set()
    # Each contour can contribute at most one raw box and four expansions.
    # Preflight this bounded universe in fixed batches. The old expensive
    # proposal cap still applies to witness-compatible boxes.
    for idx,c in enumerate(contours):
        x,y,w,h=cv2.boundingRect(c)
        if _MIN_SIDE<=w<=_MAX_SIDE and _MIN_SIDE<=h<=_MAX_SIDE and .78<=w/h<=1.28:
            raw.add((x,y,w,h))
            if hierarchy[0,idx,3]>=0:
                for inset in (1,2,3,4):
                    ew=w+2*inset;eh=h+2*inset
                    if ew<=_MAX_SIDE and eh<=_MAX_SIDE:
                        expanded.add((x-inset,y-inset,ew,eh))
    expanded=set(_preflight(sorted(expanded-raw),gray));raw=set(_preflight(sorted(raw),gray))
    if len(raw)+len(expanded)>_MAX_RAW_PROPOSALS:return None
    found=set()
    for length in (7,13,23):
        hm=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((1,length),np.uint8))
        n,_,stats,_=cv2.connectedComponentsWithStats(hm,8)
        if n>_MAX_CONTOURS:return None
        for x,y,w,h,_ in stats[1:]:
            if _MIN_SIDE-1<=w<=_MAX_SIDE and 1<=h<=max(4,.22*w):
                found.add((int(x),int(y),int(w),int(h)))
    # At most 3*MAX_CONTOURS strips exist by construction. Keep the
    # original candidate-check budget, but only scan the y-range able
    # to meet the unchanged dy predicate in each existing x-bin.
    bins=defaultdict(list)
    for l in found:bins[l[0]//8].append(l)
    for key,ls in bins.items():
        ls.sort(key=lambda l:(l[1],l[0],l[2],l[3]))
        bins[key]=([l[1] for l in ls],ls)
    checks=0;paired=[];endpoints=set()
    for x,y,w,h in sorted(found):
        reach=max(2,round(w*.2))
        for key in range((x-reach)//8,(x+reach)//8+1):
            if key not in bins:continue
            ys,ls=bins[key]
            lo=bisect_left(ys,y+.75*w);hi=bisect_right(ys,y+1.3*w)
            for index in range(lo,hi):
                u,v,p,q=ls[index]
                checks+=1
                if checks>_MAX_STRIP_CHECKS:return None
                dy=v-y
                if not (.75*w<=dy<=1.3*w and abs(u-x)<=reach and .75*w<=p<=1.28*w):continue
                bx=min(x,u);bw=max(x+w,u+p)-bx;bh=v+q-y
                if _MIN_SIDE<=bw<=_MAX_SIDE and _MIN_SIDE<=bh<=_MAX_SIDE and .78<=bw/bh<=1.28:
                    paired.append(((bx,y,bw,bh),(x,y,w,h),(u,v,p,q)))
    viable=set(_preflight(sorted(set(p[0] for p in paired)),gray))
    for box,a,b in paired:
        if box in viable:
            endpoints.update((a,b))
            if len(endpoints)>_MAX_STRIPS:return None
    raw.update(viable)
    expanded-=raw
    if len(raw)+len(expanded)>_MAX_RAW_PROPOSALS:return None
    return [(b,False) for b in sorted(raw)]+[(b,True) for b in sorted(expanded)]


def run(ctx: ImageContext) -> dict:
    if cv2 is None:raise ModuleUnavailable('opencv-python is not installed')
    g=ctx.gray;h,w=g.shape
    if min(h,w)<_MIN_SIDE*2:return {'status':'none','controls':[]}
    block=min(41,min(h,w)//2*2+1)
    mask=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,block,13)
    raw=_proposals(mask,g)
    if raw is None or len(raw)>_MAX_RAW_PROPOSALS:return {'status':'ambiguous','reason':'proposal_limit','controls':[]}
    good=[]
    for box,expanded in raw:
        z=_geometry(box,mask,g)
        if z and (not expanded or z['kind']=='square'):
            z['expanded']=expanded
            good.append(z)
            if len(good)>_MAX_VALID_PROPOSALS:return {'status':'ambiguous','reason':'candidate_limit','controls':[]}
    # Deduplicate competing contour/strip estimates by local evidence quality.
    good.sort(key=lambda z:(-z['quality'], z['expanded'], -min(z['pixel_box'][2:]), z['pixel_box']))
    unique=[]
    for z in good:
        if all(_overlap(z['pixel_box'],u['pixel_box'])<.48 for u in unique):
            unique.append(z)
    # Build aligned columns: size agreement, real spacing, repeated support.
    kept=set()
    for i,z in enumerate(unique):
        x,y,a,b=z['pixel_box'];s=min(a,b)
        column=[]
        for j,u in enumerate(unique):
            p,q,c,d=u['pixel_box']
            if u['kind']==z['kind'] and abs(p+c/2-x-a/2)<=max(2,.23*s) and .78<=c/a<=1.28 and .78<=d/b<=1.28:
                column.append(j)
        column.sort(key=lambda j:unique[j]['pixel_box'][1])
        groups=[];group=[]
        for j in column:
            if group:
                old=unique[group[-1]]['pixel_box'];new=unique[j]['pixel_box']
                gap=new[1]+new[3]/2-old[1]-old[3]/2
                if not 1.12*s<=gap<=6.5*s:
                    groups.append(group);group=[]
            group.append(j)
        if group:groups.append(group)
        for group in groups:
            if i in group and len(group)>=_MIN_COLUMN_MEMBERS and sum(unique[j]['adjacent'] for j in group)>=max(2,math.ceil(.57*len(group))) and z["adjacent"]:
                # Include no-label members only when the group as a whole has
                # substantial adjacent evidence (blank checklist lines).
                kept.update(group)
    controls=[]
    for j in sorted(kept,key=lambda j:(unique[j]['pixel_box'][1],unique[j]['pixel_box'][0])):
        z=unique[j];x,y,a,b=z['pixel_box']
        controls.append(dict(box=[round(x/w,6),round(y/h,6),round(a/w,6),round(b/h,6)],kind=z['kind'],state=z['state'],
                             outline_support=z['support'],interior_pixels=z['interior_pixels'],interior_ink_pixels=z['interior_ink_pixels'],
                             interior_background_luma=z['interior_background_luma'],surround_background_luma=z['surround_background_luma'],
                             adjacent_runs=z['adjacent_runs']))
    if len(controls)>_MAX_RESULTS:return {'status':'ambiguous','reason':'result_limit','controls':[]}
    return {'status':'observed' if controls else 'none','working_size':[w,h],'controls':controls}


def render(data: dict) -> list[str]:
    out=[f"status: {data['status']}; {len(data['controls'])} observed outlined marks"]
    for c in data['controls']:
        x,y,w,h=c['box']
        out.append(f"- {c['kind']} {c['state']} interior at ({x:.3f}, {y:.3f}, {w:.3f}, {h:.3f}); ink {c['interior_ink_pixels']}/{c['interior_pixels']}")
    if 'reason' in data:out.append(f"reason: {data['reason']}")
    return out
