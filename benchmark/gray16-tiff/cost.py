import json,resource,sys,time
from blindsight.context import load_context
p=sys.argv[1];start=time.perf_counter()
c=load_context(p,composite_alpha=True)
print(json.dumps({"seconds":time.perf_counter()-start,"peak_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "size":[c.width,c.height]}))
c.pil.close()
