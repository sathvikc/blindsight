"""Actual end-to-end native color query cost; changed masks imply different CCL work."""
from pathlib import Path
import gzip,json,os,resource,statistics,sys,time
import cv2
from blindsight import __version__,measure_color_regions
root,out=map(lambda x:Path(x).resolve(),sys.argv[1:]);os.chdir(root);cv2.setNumThreads(1)
rows=[]
for name in ('worn_brick_wall.png','rock_path.png','linotype-regression.png'):
 for color,tol,k in (('#ffffff',0,1),('#808080',0,1)):
  times=[]
  for _ in range(5):
   t=time.perf_counter();r=measure_color_regions(name,color,tolerance=tol,min_pixels=k);times.append((time.perf_counter()-t)*1000)
  raw=json.dumps(r,separators=(',',':')).encode()
  rows.append(dict(file=name,color=color,matched_pixels=r['matched_pixels'],components=r['components'],elapsed_ms=times,median_ms=statistics.median(times),json_bytes=len(raw),gzip_bytes=len(gzip.compress(raw,mtime=0))))
out.write_text(json.dumps(dict(version=__version__,rows=rows,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),indent=2)+'\n')
