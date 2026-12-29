"""Actual source-installed stress plus independent RGB24-count oracle per process."""
import hashlib,json,resource,sys,tempfile,time
from pathlib import Path
from PIL import Image
import numpy as np,cv2
from blindsight import measure_color_palette

cv2.setNumThreads(1)
mode=sys.argv[1];backend=sys.argv[2];h,w=976,4096;n=h*w
with tempfile.TemporaryDirectory() as d:
    p=Path(d,"stress.png")
    if mode=="unique":
        ids=np.arange(n,dtype=np.uint32)[::-1].reshape(h,w)
        a=np.stack([(ids>>16).astype(np.uint8),(ids>>8).astype(np.uint8),ids.astype(np.uint8)],axis=-1)
        del ids
    elif mode=="solid":
        a=np.zeros((h,w,3),np.uint8);a[:]=(1,2,3)
    elif mode=="random":
        a=np.random.default_rng(17).integers(0,256,size=(h,w,3),dtype=np.uint8)
    else:raise ValueError(mode)
    Image.fromarray(a).save(p);del a
    source_hash=hashlib.sha256(p.read_bytes()).hexdigest()
    t=time.perf_counter_ns()
    if backend=="product":
        r=measure_color_palette(p,limit=64)
        keys=("measured_pixels","distinct_colors","colors","colors_complete","listed_fraction","omitted_colors","omitted_pixels")
        result={k:r[k] for k in keys}
    else:
        # Independent count accumulation across the full fixed RGB24 range,
        # no unique/partition from product implementation. Sort by count then
        # ascending code via per-frequency scan of the count array.
        bgr=cv2.imread(str(p),cv2.IMREAD_UNCHANGED)
        ids=bgr[:,:,2].astype(np.int64)<<16
        ids|=bgr[:,:,1].astype(np.int64)<<8;ids|=bgr[:,:,0].astype(np.int64)
        counts=np.bincount(ids.ravel(),minlength=1<<24)
        distinct=int(np.count_nonzero(counts));target=min(64,distinct);entries=[]
        for freq in range(int(counts.max()),0,-1):
            choices=np.flatnonzero(counts==freq)[:target-len(entries)]
            entries.extend({"color":f"#{int(c):06x}","pixels":freq} for c in choices)
            if len(entries)==target:break
        listed=sum(x["pixels"] for x in entries)
        result={"measured_pixels":n,"distinct_colors":distinct,"colors":entries,"colors_complete":distinct==target,
                "listed_fraction":listed/n,"omitted_colors":distinct-target,"omitted_pixels":n-listed}
    elapsed=(time.perf_counter_ns()-t)/1e6
    assert result["measured_pixels"]==n
    if mode=="unique":assert result["distinct_colors"]==n and result["colors"]==[{"color":f"#{i:06x}","pixels":1} for i in range(64)]
    if mode=="solid":assert result["colors"]==[{"color":"#010203","pixels":n}]
    print(json.dumps({"mode":mode,"backend":backend,"source_sha256":source_hash,"image_size":[w,h],
           "elapsed_ms":elapsed,"process_peak_rss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
           "result":result,"canonical_sha256":hashlib.sha256(json.dumps(result,sort_keys=True,separators=(",",":")).encode()).hexdigest()}))
