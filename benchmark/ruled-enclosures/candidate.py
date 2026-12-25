"""Frozen experimental witnessed ruled geometry. No runtime/semantic contract."""
from __future__ import annotations
import numpy as np
import cv2
from collections import defaultdict

_MIN_SIDE=10
_MAX_COMPONENTS=4096
_MAX_CELLS=512
_STRIP=8


def masks(gray):
    binary=cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_MEAN_C,cv2.THRESH_BINARY_INV,15,10)
    h,w=gray.shape
    hw=max(11,(w//30)|1);vh=max(11,(h//30)|1)
    hm=cv2.morphologyEx(binary,cv2.MORPH_OPEN,np.ones((1,hw),np.uint8))&binary
    vm=cv2.morphologyEx(binary,cv2.MORPH_OPEN,np.ones((vh,1),np.uint8))&binary
    return binary,hm,vm


def complement(hm,vm):
    # A four-connected background component cannot traverse diagonal corners.
    n,labels,stats,_=cv2.connectedComponentsWithStatsWithAlgorithm(
        ((hm|vm)==0).astype(np.uint8),4,cv2.CV_32S,cv2.CCL_SAUF)
    h,w=hm.shape
    if n-1>_MAX_COMPONENTS:return None
    boxes=[]
    for x,y,bw,bh,area in stats[1:]:
        x,y,bw,bh,area=map(int,(x,y,bw,bh,area))
        if x==0 or y==0 or x+bw>=w or y+bh>=h:continue
        if min(bw,bh)<_MIN_SIDE or area<.95*bw*bh:continue
        boxes.append((x,y,x+bw,y+bh))
        if len(boxes)>_MAX_CELLS:return None
    return boxes


def max_gap(a):
    # Maximum contiguous unsupported positions in actual side samples.
    z=np.r_[False,~a,False].astype(np.int8)
    bounds=np.flatnonzero(np.diff(z))
    return int((bounds[1::2]-bounds[::2]).max()) if len(bounds) else 0


def witness(mask,start,end,bound,negative):
    """Horizontal-coordinate detector on either the image or its transpose."""
    lo=max(0,bound-_STRIP) if negative else bound
    hi=bound if negative else min(mask.shape[0],bound+_STRIP)
    if lo>=hi:return None
    rows=mask[lo:hi,start:end]>0
    length=end-start
    counts=rows.sum(axis=1)
    good=[i for i,a in enumerate(rows) if counts[i]>=.98*length and max_gap(a)<=2]
    if not good:return None
    # Closest fully supported strip, not a disjoint distant stroke.
    k=max(good) if negative else min(good)
    left=right=k
    while left-1 in good:left-=1
    while right+1 in good:right+=1
    # Retain an actual integer measured row (middle of observed strip).
    pos=(lo+left+lo+right)//2
    a=mask[pos,start:end]>0
    return dict(line=pos,strip=[lo+left,lo+right+1],start=start,end=end,
                supported=int(a.sum()),length=length,max_gap=max_gap(a))


def residual(hm,vm,b):
    x,y,X,Y=b
    # A remaining internal divider attached to an outer side is not a
    # deliberately absent rule: even if the gap joins two interiors, refuse.
    # Exclude 3px near actual corners, inspect first/last two interior
    # columns/rows of the directional ink masks.
    hx=hm[y+3:Y-3,x:X];vx=vm[y:Y,x+3:X-3]
    return (hx.size and (np.any(hx[:,:2]) or np.any(hx[:,-2:]))) or (
            vx.size and (np.any(vx[:2,:]) or np.any(vx[-2:,:])))


def shared(a,b,axis,mask):
    # Side position overlap is from measured directional strips, not
    # coordinate tolerance alone (nearby separate boxes must not join).
    lo=max(a['strip'][0],b['strip'][0]);hi=min(a['strip'][1],b['strip'][1])
    st=max(a['start'],b['start']);en=min(a['end'],b['end'])
    if hi<=lo or en-st<_MIN_SIDE:return None
    for p in range(lo,hi):
        z=mask[p,st:en]>0
        if z.sum()>=.98*(en-st) and max_gap(z)<=2:
            return dict(axis=axis,line=p,start=st,end=en,supported=int(z.sum()),max_gap=max_gap(z))
    return None


def axes(coords):
    # Keep a complete observed cluster diameter <=2 pixels; no chaining.
    groups=[]
    for x in sorted(set(coords)):
        if not groups or x-groups[-1][0]>2:groups.append([x])
        else:groups[-1].append(x)
    reps=[g[len(g)//2] for g in groups]
    index={x:i for i,g in enumerate(groups) for x in g}
    return reps,index


def measure(ctx):
    g=ctx.gray;h,w=g.shape
    if min(h,w)<_MIN_SIDE*2:return dict(status='none',groups=[],working_size=[w,h])
    _,hm,vm=masks(g);boxes=complement(hm,vm)
    if boxes is None:return dict(status='ambiguous',reason='component_cap',groups=[],working_size=[w,h])
    cells=[]
    for box in boxes:
        x,y,X,Y=box
        if residual(hm,vm,box):continue
        sides=[witness(hm,x,X,y,True),witness(vm.T,y,Y,X,False),
               witness(hm,x,X,Y,False),witness(vm.T,y,Y,x,True)]
        if any(s is None for s in sides):continue
        t,r,b,l=(s['line'] for s in sides)
        if not l<r or not t<b:continue
        cells.append(dict(box_pixels=[l,t,r,b],bbox=[l/w,t/h,r/w,b/h],sides=sides))
    parent=list(range(len(cells)))
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    edges=[]
    for i,a in enumerate(cells):
        l,t,r,b=a['sides'][3],a['sides'][0],a['sides'][1],a['sides'][2]
        for j,v in enumerate(cells[i+1:],i+1):
            L,T,R,B=v['sides'][3],v['sides'][0],v['sides'][1],v['sides'][2]
            z=shared(r,L,'x',vm.T) or shared(R,l,'x',vm.T) or shared(b,T,'y',hm) or shared(B,t,'y',hm)
            if z:
                p,q=find(i),find(j);parent[q]=p
                edges.append(dict(a=i,b=j,**z))
    groups=defaultdict(list)
    for i in range(len(cells)):groups[find(i)].append(i)
    out=[]
    for group in groups.values():
        if len(group)<4:continue
        group.sort(key=lambda i:(cells[i]['box_pixels'][1],cells[i]['box_pixels'][0],cells[i]['box_pixels'][3],cells[i]['box_pixels'][2]))
        xs,xi=axes([cells[i]['box_pixels'][k] for i in group for k in (0,2)])
        ys,yi=axes([cells[i]['box_pixels'][k] for i in group for k in (1,3)])
        if min(len(xs),len(ys))<3:continue
        cmap={i:j for j,i in enumerate(group)};cs=[]
        for i in group:
            l,t,r,b=cells[i]['box_pixels']
            cs.append(dict(**cells[i],row=yi[t],col=xi[l],row_span=yi[b]-yi[t],col_span=xi[r]-xi[l]))
        ed=[dict(**{k:v for k,v in edge.items() if k not in ('a','b')},
                 a=cmap[edge['a']],b=cmap[edge['b']]) for edge in edges if edge['a'] in cmap and edge['b'] in cmap]
        out.append(dict(x_lines=xs,y_lines=ys,cells=cs,adjacency=ed))
    out.sort(key=lambda a:(a['y_lines'][0],a['x_lines'][0]))
    return dict(status='observed' if out else 'none',groups=out,working_size=[w,h])
