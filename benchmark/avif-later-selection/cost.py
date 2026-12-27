"""Local selected-descriptor cost vs an explicit lossless PNG proxy."""
from pathlib import Path
import json,os,resource,statistics,sys,tempfile,time,gzip
from PIL import Image
from blindsight import extract
root,out=map(lambda x:Path(x).resolve(),sys.argv[1:]);os.chdir(root)
rows=[]
for name,index in [('star-8bpc.avifs',2),('sample.avif',17),('cloth.avif',7),('variable-alpha.avif',3),('colors-animated-12bpc-keyframes-0-2-3.avif',3)]:
 direct=[];proxy=[];sizes=[]
 with tempfile.TemporaryDirectory() as tmp:
  p=Path(tmp)/'proxy.png'
  for _ in range(10):
   t=time.perf_counter();d=extract(name,frame_index=index,modules=['stats','colors']);direct.append((time.perf_counter()-t)*1000)
   t=time.perf_counter()
   with Image.open(name) as im:im.seek(index);im.load();im.copy().save(p)
   a=extract(str(p),modules=['stats','colors']);proxy.append((time.perf_counter()-t)*1000)
   assert d.to_json()['modules']==a.to_json()['modules']
   sizes.append(p.stat().st_size)
  raw=json.dumps(d.to_json(),separators=(',',':')).encode()
  rows.append(dict(file=name,index=index,direct_ms=direct,proxy_ms=proxy,direct_median_ms=statistics.median(direct),proxy_median_ms=statistics.median(proxy),source_bytes=Path(name).stat().st_size,proxy_bytes=sizes[-1],text_bytes=len(d.to_text().encode()),compact_json_bytes=len(raw),gzip_json_bytes=len(gzip.compress(raw,mtime=0))))
out.write_text(json.dumps(dict(rows=rows,combined_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),indent=2)+'\n')
