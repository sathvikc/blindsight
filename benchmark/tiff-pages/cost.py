"""Cold per-process RSS of a large selected page vs ordinary trusted seek."""
import json,resource,sys
from time import perf_counter
from PIL import Image
import numpy as np
from blindsight.context import load_context

mode,path,index=sys.argv[1:]
start=perf_counter()
if mode=='selected':
    ctx=load_context(path,composite_alpha=True,page_index=int(index))
    rgb,gray=ctx.rgb,ctx.gray
else:
    with Image.open(path) as im:
        im.seek(int(index));im.load()
        visual=im.convert('RGB')
        w,h=visual.size
        if max(w,h)>1600:
            scale=1600/max(w,h)
            working=visual.resize((max(1,round(w*scale)),max(1,round(h*scale))),Image.Resampling.LANCZOS)
        else:working=visual
        rgb=np.asarray(working,dtype=np.uint8)
        gray=np.dot(rgb[...,:3],[.299,.587,.114]).astype(np.uint8)
print(json.dumps({'mode':mode,'elapsed_seconds':perf_counter()-start,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'shape':list(rgb.shape)}))
