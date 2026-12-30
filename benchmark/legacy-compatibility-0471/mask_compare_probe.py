import cv2 as cv,numpy as np,time,statistics,json,sys
rng=np.random.default_rng(2912);diff=[];errors=[];checks=0
for h in range(1,34):
 for w in range(1,24):
  a=rng.integers(0,6,size=(h,w),dtype=np.int32)
  for labels in (a,a.T,a[:,::-1]):
   for n in range(6):
    out=np.empty(labels.shape,np.uint8);np.equal(labels,n,out=out);checks+=1
    oracle=np.array([[int(int(v)==n) for v in row]for row in labels],np.uint8)
    assert np.array_equal(out,oracle) and cv.countNonZero(out)==int(oracle.sum())
    prior=np.empty(labels.shape,np.uint8)
    try:cv.compare(labels,n,cv.CMP_EQ,dst=prior)
    except cv.error as e:errors.append({'shape':labels.shape,'label':n,'error':str(e).splitlines()[0]});continue
    if not np.array_equal(prior!=0,out!=0):diff.append({'shape':labels.shape,'label':n})
assert not diff
results=[]
for name,shape,n in [('dense',(976,4096),1),('fragmented',(976,4096),32),('odd',(973,4093),32),('ordinary',(723,1105),8)]:
 h,w=shape;a=np.ones(shape,np.int32) if n==1 else np.zeros(shape,np.int32)
 if n>1:a[::2,::2]=np.arange(1,a[::2,::2].size+1,dtype=np.int32).reshape(a[::2,::2].shape)
 scratch=np.empty(shape,np.uint8)
 for rep in range(7):
  for op in rng.permutation(['cv_compare','np_equal']):
   start=time.perf_counter();out=[]
   for lbl in range(1,n+1):
    if op=='cv_compare':cv.compare(a,lbl,cv.CMP_EQ,dst=scratch)
    else:np.equal(a,lbl,out=scratch)
    xs=np.flatnonzero(scratch.any(axis=0));ys=np.flatnonzero(scratch.any(axis=1));out.append([int(xs[0]),int(ys[0]),int(xs[-1])+1,int(ys[-1])+1,cv.countNonZero(scratch)])
   results.append({'case':name,'rep':rep,'op':str(op),'ms':(time.perf_counter()-start)*1e3,'out':out})
 for op in ['cv_compare','np_equal']:
  print(name,op,round(statistics.median(x['ms']for x in results if x['case']==name and x['op']==op),3))
 assert len({str(x['out'])for x in results if x['case']==name})==1
print(cv.__version__,np.__version__,checks,'actual compare errors',len(errors),'only shape',set(tuple(x['shape'])for x in errors),'wrong masks',len(diff))
open(sys.argv[1],'w').write(json.dumps({'opencv':cv.__version__,'numpy':np.__version__,'checks':checks,'cv_compare_errors':errors,'diff':diff,'timings':results},indent=2)+'\n')
