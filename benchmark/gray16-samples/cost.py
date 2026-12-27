"""Fresh-process measured-context time/RSS, excluding reference calculation."""
import json,resource,sys,time,subprocess,os
from pathlib import Path
if len(sys.argv)==3 and sys.argv[1]=='--child':
    from blindsight.context import load_context
    start=time.perf_counter();ctx=load_context(sys.argv[2],composite_alpha=True)
    print(json.dumps(dict(seconds=time.perf_counter()-start,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          size=[ctx.width,ctx.height],working=list(ctx.rgb.shape))))
    ctx.pil.close();sys.exit(0)
base,candidate,images,out=map(lambda x:Path(x).resolve(),sys.argv[1:5]);results={}
for p in ('dirt.png','film.png'):
    runs={}
    for label,target in [('base',base),('candidate',candidate)]:
        runs[label]=[json.loads(subprocess.check_output([sys.executable,__file__,'--child',str(images/p)],
                    env=dict(os.environ,PYTHONPATH=str(target),OMP_THREAD_LIMIT='1'),text=True)) for _ in range(3)]
    results[p]=runs
out.write_text(json.dumps(results,indent=2)+'\n');print(results)
