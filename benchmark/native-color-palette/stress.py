"""Read-only exact packed RGB color histogram near existing 4M pixel cap."""
import json,time,sys,resource
from pathlib import Path
import numpy as np
# Same read-only kernel from the frozen evaluation script.
exec(compile(Path("measure.py").read_text().split("out={};cache={}",1)[0],"measure.py","exec"))
mode=sys.argv[1];H,W=976,4096;N=H*W
if mode=="unique":
    k=np.arange(N,dtype=np.uint32).reshape(H,W)
    a=np.stack([(k>>16).astype(np.uint8),(k>>8).astype(np.uint8),k.astype(np.uint8)],axis=-1)
    del k
elif mode=="solid":
    a=np.zeros((H,W,3),np.uint8);a[:]=(1,2,3)
else:raise ValueError(mode)
start=time.perf_counter_ns();r=histogram_numpy(a,64);ms=(time.perf_counter_ns()-start)/1e6
assert r["measured_pixels"]==N
if mode=="unique":
 assert r["distinct_colors"]==N and r["omitted_colors"]==N-64 and r["omitted_pixels"]==N-64
 assert r["colors"]==[{"color":f"#{i:06x}","pixels":1} for i in range(64)]
else:assert r["distinct_colors"]==1 and r["omitted_pixels"]==0 and r["colors"]==[{"color":"#010203","pixels":N}]
print(json.dumps({"mode":mode,"pixels":N,"distinct":r["distinct_colors"],"packed_bytes":N*4,"color_values_max_bytes":r["distinct_colors"]*4,
 "count_max_bytes":r["distinct_colors"]*8,"threshold_partition_max_bytes":r["distinct_colors"]*8,
 "response_bytes":len(json.dumps(r,separators=(",",":")).encode()),"elapsed_ms":ms,"whole_process_peak_rss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))
