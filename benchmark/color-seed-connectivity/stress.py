"""Report real product counts, explicit array budgets and process peak RSS (not incremental)."""
import json,resource,time,sys,tempfile
from pathlib import Path
from PIL import Image
import numpy as np,cv2
from blindsight import measure_color_connectivity
cv2.setNumThreads(1)
mode=sys.argv[1];H,W=976,4096
with tempfile.TemporaryDirectory() as d:
    p=Path(d,"mask.png")
    a=np.zeros((H,W,3),np.uint8)
    if mode=="dense":
        a[:]=(17,34,51);points=[[0,0],[W-1,H-1]]
    elif mode=="dots":
        a[::2,::2]=(17,34,51);points=[[2*i,0] for i in range(32)]
    elif mode=="stripes":
        a[:,::2]=(17,34,51);points=[[2*i,0] for i in range(32)]
    else:raise ValueError(mode)
    Image.fromarray(a).save(p);del a
    start=time.perf_counter_ns();r=measure_color_connectivity(p,"#112233",points=points);ms=(time.perf_counter_ns()-start)/1e6
    expected=H*W if mode=="dense" else 1 if mode=="dots" else H
    assert len(r["groups"])==(1 if mode=="dense" else 32)
    assert all(g["matched_pixels"]==expected for g in r["groups"])
    print(json.dumps({"mode":mode,"image_size":[W,H],"raster_pixels":H*W,
     "label_bytes":H*W*4,"scratch_bytes":H*W,"mask_bytes":H*W,"decoded_rgb_bytes":H*W*3,
     "selected_groups":len(r["groups"]),"group_counts":[g["matched_pixels"] for g in r["groups"]],
     "compact_response_bytes":len(json.dumps(r,separators=(",",":")).encode()),
     "elapsed_ms":ms,"process_peak_rss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))
