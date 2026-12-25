"""Experimental light corridor from actual OCR extents and raster, no OCR calls."""
from __future__ import annotations
import numpy as np

# Fixed before seeing confirmation results. A stripe spans ~2–4 ordinary
# printed lines. Require sustained support, not one row, a missing word or a
# center-based split. A 0.6%-wide corridor must itself remain visibly light.
STRIPES=24
MIN_STRONG=6
MIN_STRONG_RATIO=.80
MIN_SIDE_WORDS=6
MIN_SIDE_WIDTH=.12
MAX_EDGE_DISTANCE=.08
MIN_GUTTER_WIDTH=.006
MAX_DISTINCT=.08
MAX_INK=.015


def _abstain(reason):
    return {"status":"abstain","reason":reason}


def _side_support(boxes, boundary, width, median_height, *, reverse=False):
    # Prefix extrema for words entirely to the left of each boundary. The
    # reflected right side uses the same predicate.
    if reverse:
        boxes=boxes.copy()
        boxes[:,[0,2]]=width-boxes[:,[2,0]]
        boundary=width-boundary
    order=np.argsort(boxes[:,2],kind="stable")
    boxes=boxes[order];ends=boxes[:,2]
    counts=np.searchsorted(ends,boundary,side="right")
    idx=np.maximum(counts-1,0)
    mins=np.minimum.accumulate(boxes[:,0])
    cy=(boxes[:,1]+boxes[:,3])/2
    ylo=np.minimum.accumulate(cy);yhi=np.maximum.accumulate(cy)
    return ((counts>=MIN_SIDE_WORDS)&(ends[idx]-mins[idx]>=MIN_SIDE_WIDTH*width)
            &(boundary-ends[idx]<=MAX_EDGE_DISTANCE*width)
            &(yhi[idx]-ylo[idx]>=.75*median_height))


def detect(gray, ocr):
    words=ocr.get("word_extents")
    if words is None or ocr.get("word_boxes_truncated"):return _abstain("missing_or_truncated_words")
    if len(words)<40:return _abstain("too_few_words")
    h,w=gray.shape
    background=float(np.quantile(gray,.90))
    if background<180:return _abstain("not_light_background")
    # A fixed contrast relative to page highlight admits warm paper but
    # does not interpret colored pages or low-contrast text as blank.
    ink=gray < background-36
    bxs=[];ids=[];tilted=0
    for i,word in enumerate(words):
        bbox=word.get("bbox");quad=word.get("quad")
        if not word.get("within_image") or bbox is None or quad is None:continue
        # Existing extents are normalized native rectangles possibly mapped
        # back from deskew. Vertical or slanted axes are out of scope.
        p,q=quad[:2];dx=q[0]-p[0];dy=q[1]-p[1]
        if dx<=0 or abs(dy)>.0524*dx*h/w:
            tilted+=1;continue
        bxs.append([bbox[0]*w,bbox[1]*h,bbox[2]*w,bbox[3]*h]);ids.append(i)
    if tilted>len(words)*.10:return _abstain("tilted_words")
    if len(bxs)<.9*len(words):return _abstain("too_many_unlocated_words")
    boxes=np.array(bxs,dtype=float)
    median=float(np.median(boxes[:,3]-boxes[:,1]))
    if median<2 or median>h*.05:return _abstain("unsupported_word_scale")
    yedges=np.round(np.linspace(0,h,STRIPES+1)).astype(int)
    x=np.arange(w)
    half=max(2,int(np.ceil(MIN_GUTTER_WIDTH*w/2)))
    left=x-half;right=x+half+1
    eligible=(left>=.18*w)&(right<=.82*w)
    p0=np.clip(left,0,w);p1=np.clip(right,0,w)
    widths=np.maximum(1,p1-p0)
    clear=np.zeros((STRIPES,w),dtype=bool);strong=clear.copy()
    fractions=np.zeros((STRIPES,w),dtype=float)
    cy=(boxes[:,1]+boxes[:,3])/2
    for s,(y0,y1) in enumerate(zip(yedges[:-1],yedges[1:])):
        if y1<=y0:continue
        rows=ink[y0:y1]
        prefix=np.pad(np.cumsum(rows,axis=1,dtype=np.int32),((0,0),(1,0)))
        occupied=prefix[:,p1]-prefix[:,p0]
        fraction=occupied.sum(axis=0)/(widths*(y1-y0))
        fractions[s]=fraction
        # A dark stroke traversing the corridor is contrary evidence, even
        # if the total area of that thin stroke is very small.
        raster=(fraction<=MAX_INK)&(~np.any(occupied>=.60*widths,axis=0))
        crossing=boxes[(boxes[:,1]<y1)&(boxes[:,3]>y0)]
        blocked=np.zeros(w+1,dtype=np.int32)
        for a,_,b,_ in crossing:
            lo=max(0,int(np.floor(a-half)));hi=min(w,int(np.ceil(b+half+1)))
            blocked[lo]+=1;blocked[hi]-=1
        clear[s]=eligible&raster&(np.cumsum(blocked[:-1])==0)
        local=boxes[(cy>=y0)&(cy<y1)]
        if len(local)<2*MIN_SIDE_WORDS:continue
        strong[s]=clear[s]&_side_support(local,left,w,median)&_side_support(local,right,w,median,reverse=True)
    best=[]
    for i in np.flatnonzero(eligible):
        # Maximal runs of light, noncrossed strips with at most one weak
        # gap between strongly supported strips. Trim blank leading/trailing
        # stripes; do not silently call empty margins a body region.
        hits=np.flatnonzero(strong[:,i]);runs=[]
        run=[]
        for s in hits:
            if run and (s-run[-1]>2 or not clear[run[-1]:s+1,i].all()):
                runs.append(run);run=[]
            run.append(int(s))
        if run:runs.append(run)
        eligible_runs=[r for r in runs if len(r)>=MIN_STRONG and len(r)/(r[-1]-r[0]+1)>=MIN_STRONG_RATIO]
        if eligible_runs:
            r=max(eligible_runs,key=lambda r:(len(r),r[-1]-r[0],-r[0]))
            best.append((int(i),r))
    if not best:return _abstain("no_sustained_light_corridor")
    # Distinct corridors at unrelated horizontal positions cannot establish
    # one two-lane body; do not arbitrarily select one of three columns.
    if best[-1][0]-best[0][0]>MAX_DISTINCT*w:return _abstain("competing_corridors")
    strongest=max(len(r) for _,r in best)
    candidates=[(i,r) for i,r in best if len(r)==strongest]
    # Choose the center of the strongest contiguous candidate interval, not
    # a guessed image center. If gaps divide it, preserve actual candidates.
    mid=(candidates[0][0]+candidates[-1][0])/2
    i,r=min(candidates,key=lambda p:abs(p[0]-mid))
    y0,y1=yedges[r[0]],yedges[r[-1]+1];l,rr=left[i],right[i]
    body=(boxes[:,1]>=y0)&(boxes[:,3]<=y1)
    # These are only actual observed words wholly inside each side.
    a=[ids[n] for n in np.flatnonzero(body&(boxes[:,2]<l))]
    b=[ids[n] for n in np.flatnonzero(body&(boxes[:,0]>rr))]
    return {"status":"measured","gutter":[l/w,rr/w],"band":[y0/h,y1/h],
            "left":a,"right":b,"strong_stripes":len(r),
            "max_ink_fraction":float(fractions[r[0]:r[-1]+1,i].max()),
            "threshold":background-36}
