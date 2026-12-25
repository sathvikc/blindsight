"""Frozen experiment: caller-calibrated visible baseline-connected color rectangles."""
from PIL import Image
import numpy as np
import cv2
from blindsight.modules.regions import _segment,_components

def calibration(im,axis,plot,ticks):
    h,w=im.shape[:2]
    if im.shape!=(h,w,3) or w*h>4_000_000 or max(w,h)>2400:return None,'input_cap'
    if axis not in ('x','y') or not 3<=len(ticks)<=16:return None,'unsupported_calibration'
    x0,y0,x1,y1=plot
    if not 0<=x0<x1<=w or not 0<=y0<y1<=h:return None,'bad_plot'
    p=np.asarray(ticks,float)
    if p.shape!=(len(ticks),2) or not np.isfinite(p).all() or len(set(p[:,0]))!=len(ticks):return None,'bad_ticks'
    amin,amax=(x0,x1) if axis=='x' else (y0,y1)
    if np.any(p[:,0]<amin-2) or np.any(p[:,0]>amax+2):return None,'ticks_outside_plot'
    # Fit pixel coordinate as affine function of value; interpret residual in pixels.
    if np.ptp(p[:,1])<=0:return None,'bad_ticks'
    slope,inter=np.polyfit(p[:,1],p[:,0],1)
    if not np.isfinite(slope) or abs(slope)<1e-12:return None,'bad_ticks'
    residual=float(np.max(np.abs(p[:,0]-(inter+slope*p[:,1]))))
    if residual>1.5:return None,'nonlinear_ticks'
    if inter<amin-2 or inter>amax+2:return None,'zero_not_visible'
    a=im[y0:y1,x0:x1]
    if axis=='y':a=a.transpose(1,0,2)
    lane_origin=y0 if axis=='x' else x0
    return dict(a=a,base=float(inter-amin),origin=amin,lane_origin=lane_origin,
                slope=float(slope),zero=float(inter),residual=residual,axis=axis,
                unit_per_pixel=abs(1/float(slope))),None

def background(a):
    # Dominant quantized color bin, median true pixels within it.
    rgb=a.reshape(-1,3).astype(np.int32)
    key=((rgb[:,0]>>4)<<8)|((rgb[:,1]>>4)<<4)|(rgb[:,2]>>4)
    mode=int(np.argmax(np.bincount(key,minlength=4096)))
    return np.median(rgb[key==mode],axis=0)

def runs(colors,bg):
    out=[];i=0;n=len(colors)
    while i<n:
        if np.max(np.abs(colors[i]-bg))<30:i+=1;continue
        j=i+1
        while j<n and np.max(np.abs(colors[j]-colors[i]))<=25 and np.max(np.abs(colors[j]-bg))>=30:j+=1
        if 5<=j-i<=.35*n:out.append((i,j,np.median(colors[i:j],axis=0)))
        i=j
    return out

def bar_record(c,l,r,near,far,color,coverage=None):
    v=(far-c['base'])/c['slope']; lo=min(near,far)+c['origin'];hi=max(near,far)+c['origin']
    p=l+c['lane_origin'];q=r+c['lane_origin']
    box=[lo,p,hi,q] if c['axis']=='x' else [p,lo,q,hi]
    return {'center':(p+q)/2,'endpoint':far+c['origin'],'value':float(v),'box':box,
            'rgb':[int(round(x)) for x in color],**({'support':float(coverage)} if coverage is not None else {})}

def candidate(im,axis,plot,ticks):
    c,err=calibration(im,axis,plot,ticks)
    if err:return {'status':'abstain','reason':err,'bars':[]}
    a=c['a'].astype(np.int16);n,m=a.shape[:2];b=c['base'];bg=background(a)
    bars=[]
    def refuse(reason):return {'status':'abstain','reason':reason,'bars':[]}
    for sign in (1,-1):
        if sign==1:
            space=np.arange(max(0,int(np.floor(b))),m)
            strip=np.arange(max(0,int(np.floor(b))+2),min(m,int(np.floor(b))+6))
        else:
            space=np.arange(min(m-1,int(np.ceil(b))-1),-1,-1)
            strip=np.arange(max(0,int(np.ceil(b))-6),max(0,int(np.ceil(b))-2))
        if len(strip)<3 or len(space)<5:continue
        med=np.median(a[:,strip],axis=1)
        for l,r,color in runs(med,bg):
            inset=int(np.floor((r-l)*.15));z=a[l+inset:r-inset,space]
            agree=np.max(np.abs(z-color),axis=2)<=25
            support=agree.mean(axis=0)
            ok=np.flatnonzero(support>=.70)
            if not len(ok) or ok[0]>max(3,.015*m):continue
            end=int(ok[0]);first=end
            for idx in ok[1:]:
                if idx-end>3:break
                end=int(idx)
            if end-first+1<5 or float(agree[:,first:end+1].mean())<.85:continue
            # Offscreen or connected different solid color: do not mistake a segment for a whole bar.
            if end==len(space)-1:return refuse('endpoint_at_plot_boundary')
            for k in range(end+1,min(end+4,len(space)-2)):
                tail=z[:,k:k+3,:]
                other=np.median(tail.reshape(-1,3),axis=0)
                if np.max(np.abs(other-bg))>=30 and np.max(np.abs(other-color))>25:
                    matches=(np.max(np.abs(tail-other),axis=2)<=25).mean(axis=0)
                    if np.all(matches>=.65):return refuse('possible_stack')
            start=space[first] if sign==1 else space[first]+1
            far=space[end]+1 if sign==1 else space[end]
            bars.append(bar_record(c,l,r,start,far,color,agree[:,first:end+1].mean()))
            if len(bars)>128:return refuse('bar_cap')
    # Distinct side bars at same lane are ambiguous rather than guessed.
    bars.sort(key=lambda x:x['center'])
    for x,y in zip(bars,bars[1:]):
        a0,a1=(x['box'][1],x['box'][3]) if axis=='x' else (x['box'][0],x['box'][2])
        b0,b1=(y['box'][1],y['box'][3]) if axis=='x' else (y['box'][0],y['box'][2])
        if min(a1,b1)-max(a0,b0)>1:return refuse('competing_lanes')
    if not bars:return refuse('no_bar_witness')
    return {'status':'measured','bars':bars,'axis':axis,'zero':c['zero'],'unit_per_pixel':c['unit_per_pixel'],'tick_max_error_px':c['residual']}

def baseline(im,axis,plot,ticks,native=False):
    c,err=calibration(im,axis,plot,ticks)
    if err:return {'status':'abstain','reason':err,'bars':[]}
    a=c['a'];n,m=a.shape[:2];b=c['base'];bg=background(a)
    comps=[]
    if native:
        labels,rgb,gray=_segment(Image.fromarray(a))
        for region in _components(labels,rgb,gray):
            if region['background']:continue
            v0,l,v1,r=region['bbox'];x0=v0*m;x1=v1*m;y0=l*n;y1=r*n
            rgbval=[int(region['hex'][i:i+2],16) for i in (1,3,5)]
            comps.append((x0,y0,x1,y1,rgbval,region['area_frac']*m*n/max((x1-x0)*(y1-y0),1)))
    else:
        q=np.asarray(Image.fromarray(a).quantize(colors=16,method=Image.MEDIANCUT));qpal=np.asarray(Image.fromarray(a).quantize(colors=16,method=Image.MEDIANCUT).getpalette(),dtype=np.int16).reshape(-1,3)
        for k in np.unique(q):
            pal=qpal[k]
            if np.max(np.abs(pal-bg))<30:continue
            mask=(q==k).astype(np.uint8)
            count,lab,stats,_=cv2.connectedComponentsWithStats(mask)
            for x,y,w,h,ar in stats[1:]:
                comps.append((int(x),int(y),int(x+w),int(y+h),pal.tolist(),ar/(w*h)))
    bars=[]
    for x0,y0,x1,y1,color,fill in comps:
        if np.max(np.abs(np.asarray(color)-bg))<30 or not 5<=y1-y0<=.35*n or x1-x0<5 or fill<.70:continue
        if abs(x0-b)<=max(3,.015*m) and x1>b+4:far=x1;near=x0
        elif abs(x1-b)<=max(3,.015*m) and x0<b-4:far=x0;near=x1
        else:continue
        if far<=0 or far>=m:continue
        bars.append(bar_record(c,y0,y1,near,far,color,fill))
    return {'status':'measured' if bars else 'abstain','bars':sorted(bars,key=lambda t:t['center'])}
