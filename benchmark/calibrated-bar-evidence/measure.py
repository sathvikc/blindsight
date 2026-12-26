"""Compare established calibrated geometry, existing color evidence and projection."""
import sys,json,math,itertools,time
from pathlib import Path
from hashlib import sha256
import cv2
import numpy as np
from PIL import Image
from blindsight import measure_color_regions

HERE=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:3])
freeze=json.loads((HERE/'freeze.json').read_text())
sources={s['id']:s for s in freeze['sources']}
cv2.setNumThreads(1)

def refuse(reason):return dict(status='abstain',reason=reason)
def calibration(c):
    if c['declared']!='linear-solid':return refuse('unsupported-declaration')
    try:
        (p0,v0),(p1,v1)=c['ticks']
        if not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in [p0,p1,v0,v1]):return refuse('invalid-calibration')
        if abs(p1-p0)<40 or v0==v1:return refuse('invalid-calibration')
        a=0 if c['axis']=='x' else 1
        if abs(c['baseline']-p0)>2:return refuse('invalid-baseline')
        p=c['plot'];b=c['band']
        if not (p[a]-2<=p0<=p[a+2]+2 and p[a]-2<=p1<=p[a+2]+2 and p[1-a]<=b[0]<b[1]<=p[3-a]):return refuse('invalid-plot')
        return (a,p0,v0,p1,v1,1 if p1>p0 else -1)
    except (TypeError,ValueError,IndexError,KeyError):return refuse('invalid-calibration')
def endpoint(c,cal,z):
    a,p0,v0,p1,v1,d=cal
    if not min(p0,p1)-2<=z<=max(p0,p1)+2:return refuse('outside-calibration')
    interp=lambda p,q,e:v0+(v1-v0)*(e-p)/(q-p)
    value=interp(p0,p1,z)
    interval=[interp(p0+i,p1+j,z+k) for i,j,k in itertools.product((-2,2),repeat=3)]
    return dict(status='measured',edge=z,value=value,sensitivity=[min(interval),max(interval)])
def boxes(mask):
    n,_,stats,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8),8)
    return [dict(box_pixels=[int(x),int(y),int(x+w),int(y+h)],pixels=int(size)) for x,y,w,h,size in stats[1:] if size>=4]
def component(c,cal,regions):
    a,p0,v0,p1,v1,d=cal;p=c['plot'];b=c['band']
    found=[]
    for r in regions:
        q=r['box_pixels']
        # A component crossing the plot boundary is ambiguous; don't clip it.
        transverse=max(0,min(q[3-a],b[1])-max(q[1-a],b[0]))
        if transverse<.75*(b[1]-b[0]):continue
        if q[a+2]-q[a]<4 or r['pixels']<.75*(q[2]-q[0])*(q[3]-q[1]):continue
        if q[a+2]<=p[a] or q[a]>=p[a+2]:continue
        if q[0]<p[0]-2 or q[1]<p[1]-2 or q[2]>p[2]+2 or q[3]>p[3]+2:return refuse('crosses-plot')
        found.append(q)
    if len(found)!=1:return refuse('missing-or-ambiguous-component')
    q=found[0]
    if abs(q[a if d>0 else a+2]-p0)>3:return refuse('not-baseline-anchored')
    return endpoint(c,cal,q[a+2 if d>0 else a])
def project(c,cal,mask):
    a,p0,v0,p1,v1,d=cal;l,t,r,b=c['plot'];s,e=c['band']
    if e-s>8:s+=1;e-=1
    coverage=mask[s:e,l:r].mean(0) if a==0 else mask[t:b,s:e].mean(1)
    start=l if a==0 else t
    inds=np.flatnonzero(coverage>=.75)
    runs=[z for z in np.split(inds,np.flatnonzero(np.diff(inds)>1)+1) if len(z)>=4] if len(inds) else []
    if len(runs)!=1:return refuse('missing-or-ambiguous-run')
    lo,hi=int(runs[0][0])+start,int(runs[0][-1])+start+1
    if abs((lo if d>0 else hi)-p0)>3:return refuse('not-baseline-anchored')
    return endpoint(c,cal,hi if d>0 else lo)
def grade(c,res,cal):
    if res['status']!='measured':return {**res,'correct_abstention':c['expected']=='abstain'}
    if not isinstance(c['value'],(int,float)):return {**res,'unsupported_accepted':True}
    a,p0,v0,p1,v1,d=cal;err=abs(res['value']-c['value']);tol=c['rounding']/2+2*abs((v1-v0)/(p1-p0))
    return {**res,'error':err,'normalized_error':err/abs(v1-v0),'acceptable':err<=tol,'tolerance':tol,'rounds_to_published':abs(res['value']-c['value'])<c['rounding']/2,
            'published_interval_overlaps_sensitivity':res['sensitivity'][0]<=c['value']+c['rounding']/2 and res['sensitivity'][1]>=c['value']-c['rounding']/2,
            'unsupported_accepted':c['expected']=='abstain'}
rows=[];query_cache={}
for c in freeze['cases']:
    source=sources[c['source']];path=root/(source['id']+'.png')
    assert sha256(path.read_bytes()).hexdigest()==source['raster_sha256']
    cal=calibration(c);results={}
    if isinstance(cal,dict):
        results={k:cal for k in ('opencv-components','existing-color-regions','projection')}
    else:
        im=np.asarray(Image.open(path).convert('RGB'))
        color=np.array([int(c['color'][i:i+2],16) for i in (1,3,5)],dtype=np.int16)
        mask=np.all(np.abs(im.astype(np.int16)-color)<=8,axis=2)
        results['opencv-components']=component(c,cal,boxes(mask))
        key=(str(path),c['color'])
        if key not in query_cache:query_cache[key]=measure_color_regions(path,c['color'],tolerance=8,min_pixels=4)
        query=query_cache[key]
        results['existing-color-regions']=component(c,cal,query['regions']) if query.get('regions_complete') else refuse(query['status'])
        results['projection']=project(c,cal,mask)
    rows.append(dict(id=c['id'],source=c['source'],agency=source['agency'],expected=c['expected'],value=c['value'],results={k:grade(c,v,cal) for k,v in results.items()}))
    print(c['id'],[(k,v.get('value',v.get('reason'))) for k,v in results.items()],flush=True)
out.write_text(json.dumps(dict(freeze_sha256=sha256((HERE/'freeze.json').read_bytes()).hexdigest(),versions={'opencv':cv2.__version__,'numpy':np.__version__,'pillow':Image.__version__},rows=rows),indent=2)+'\n')
