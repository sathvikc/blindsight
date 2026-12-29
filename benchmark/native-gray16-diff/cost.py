"""Measure strict validation cost against the prior permissive gray16 prototype.

Both paths use the same environment. The large workload tiles the real
CC0 source then crops to 4M pixels; this isn't a separate source family.
"""
from pathlib import Path
import json,os,subprocess,sys
import cv2,numpy as np
from statistics import median

root=Path(sys.argv[1]).resolve()
before=Path(sys.argv[2]).resolve()
after=Path(sys.argv[3]).resolve()
source=root/'wood_floor.png'
pixels=cv2.imread(str(source),cv2.IMREAD_UNCHANGED)
large=np.tile(pixels,(2,2))[:2000,:2000]
large_source=root/'large.png';large_edited=root/'large-roundtrip.png'
assert cv2.imwrite(str(large_source),large)
assert cv2.imwrite(str(large_edited),(((large.astype(np.uint32)+128)//257)*257).astype(np.uint16))
cases=[("1M actual",source,root/'wood_floor-8-bit-roundtrip.png'),
       ("4M tiled",large_source,large_edited)]
snippet=r"""
import cv2,json,sys,time,resource
from blindsight import compare_pixel_changes
cv2.setNumThreads(1)
a,b=sys.argv[1:]
start=time.perf_counter()
out=compare_pixel_changes(a,b,sample_mode='gray16')
print(json.dumps({'ms':(time.perf_counter()-start)*1000,'peak_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  'changed_pixels':out['changed_pixels'],'components':out['components'],'status':out['status']}))
"""
rows=[]
for label,a,b in cases:
    sequences={"permissive":[],"strict":[]}
    for i in range(6):
        for name,src in ([('permissive',before),('strict',after)] if i%2==0 else [('strict',after),('permissive',before)]):
            result=json.loads(subprocess.check_output([sys.executable,'-c',snippet,str(a),str(b)],
                                  cwd=root,env={**os.environ,'PYTHONPATH':str(src)},text=True,timeout=90))
            if i:
                sequences[name].append(result)
    assert len({(r['changed_pixels'],r['components'],r['status']) for group in sequences.values() for r in group})==1
    rows.append({"workload":label,"source_bytes":a.stat().st_size,"edited_bytes":b.stat().st_size,
                 "raw":sequences,"medians":{name:{"ms":median(r['ms'] for r in records),
                     "peak_kib":median(r['peak_kib'] for r in records)} for name,records in sequences.items()}})
print(json.dumps(rows,indent=2))
