import cv2 as cv,numpy as np,json,statistics,time,sys
rng=np.random.default_rng(1977)
def scalar(a):
 yy,xx=np.nonzero(a)
 return (int(xx.min()),int(yy.min()),int(xx.max()-xx.min()+1),int(yy.max()-yy.min()+1)) if len(xx) else (0,0,0,0)
def numpy_projection(a):
 xx=np.flatnonzero(a.any(axis=0));yy=np.flatnonzero(a.any(axis=1))
 return (int(xx[0]),int(yy[0]),int(xx[-1]-xx[0]+1),int(yy[-1]-yy[0]+1)) if len(xx) else (0,0,0,0)
def cv_projection(a):
 xx=np.flatnonzero(cv.reduce(a,0,cv.REDUCE_MAX,dtype=cv.CV_8U));yy=np.flatnonzero(cv.reduce(a,1,cv.REDUCE_MAX,dtype=cv.CV_8U))
 return (int(xx[0]),int(yy[0]),int(xx[-1]-xx[0]+1),int(yy[-1]-yy[0]+1)) if len(xx) else (0,0,0,0)
def cv_rect(a):return tuple(cv.boundingRect(a))
checks=0;diff={k:[] for k in ['cv_rect','numpy_projection','cv_projection']}; methods={'cv_rect':cv_rect,'numpy_projection':numpy_projection,'cv_projection':cv_projection}
for w in range(1,34):
 for h in range(1,24):
  masks=[]
  for x in (0,w//2,w-1):
   for y in (0,h//2,h-1):
    a=np.zeros((h,w),np.uint8);a[y,x:min(x+3,w)]=255;masks.append(a)
  masks.extend([np.full((h,w),255,np.uint8),np.zeros((h,w),np.uint8),np.where(rng.random((h,w))<.15,255,0).astype(np.uint8)])
  for a in masks:
   for view in (a,a[:,::-1],a.T):
    expect=scalar(view);checks+=1
    for k,f in methods.items():
     got=f(view)
     if got!=expect:diff[k].append({'shape':view.shape,'strides':view.strides,'expected':expect,'got':got,'witness':np.argwhere(view).tolist()[:20]})
print(cv.__version__,np.__version__,checks,{k:len(v) for k,v in diff.items()},flush=True)
for k,v in diff.items():print(k,v[:3],flush=True)
# Representative actual selected geometry cost: same scratch mask, 32 fragmented groups vs dense, same compare/count path.
results=[]
for name,shape,labels,groups in [('dense',(976,4096),None,[1]),('fragmented',(976,4096),None,list(range(1,33))),('odd',(973,4093),None,list(range(1,33)))]:
 h,w=shape;lab=np.ones(shape,np.int32) if name=='dense' else np.zeros(shape,np.int32)
 if name!='dense':lab[::2,::2]=np.arange(1,lab[::2,::2].size+1,dtype=np.int32).reshape(lab[::2,::2].shape)
 scratch=np.empty(shape,np.uint8)
 for _ in range(5):
  for k in rng.permutation(list(methods)):
   a=time.perf_counter();boxes=[]
   for label in groups:
    cv.compare(lab,label,cv.CMP_EQ,dst=scratch);boxes.append([*methods[k](scratch),int(cv.countNonZero(scratch))])
   results.append({'name':name,'method':str(k),'ms':(time.perf_counter()-a)*1e3,'boxes':boxes})
for n in ('dense','fragmented','odd'):
 print(n,{k:round(statistics.median(x['ms'] for x in results if x['name']==n and x['method']==k),2)for k in methods},flush=True)
open(sys.argv[1],'w').write(json.dumps({'opencv':cv.__version__,'numpy':np.__version__,'checks':checks,'diff':diff,'timing':results},indent=2)+'\n')
