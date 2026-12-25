import json,statistics,time,resource
from pathlib import Path
import cv2
from blindsight import extract,__version__
cv2.setNumThreads(1)
rows=[]
for item in json.load(open("manifest.json")):
    p=Path(item["file"]).resolve();s=time.monotonic()
    extract(str(p))
    elapsed=time.monotonic()-s
    rows.append([item["id"],round(elapsed,5)])
    print(item["id"],elapsed,flush=True)
print(json.dumps({"version":__version__,"timings":rows,"median":statistics.median(x[1] for x in rows),"max":max(x[1] for x in rows),"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}),flush=True)
