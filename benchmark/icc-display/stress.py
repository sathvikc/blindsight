"""Descriptive fresh-process latency/RSS for two actual large images, no speed claim."""
import json,os,subprocess,sys,statistics
from pathlib import Path
installed,source,out=map(lambda p:Path(p).resolve(),sys.argv[1:4])
code="""import json,resource,sys,time,blindsight
assert blindsight.__version__=='0.29.0'
t=time.perf_counter()
d=blindsight.extract(sys.argv[1],modules=['stats','colors'],color_mode=sys.argv[2])
print(json.dumps({'seconds':time.perf_counter()-t,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'size':[d.width,d.height]}))
"""
rows=[]
for name in ("p3-buttercup.jpg","adobe-birds.png","cmyk-switch.jpg"):
 for rep in range(3):
  for mode in (("decoded","icc-srgb") if rep%2==0 else ("icc-srgb","decoded")):
   p=subprocess.run([sys.executable,"-c",code,str(source/name),mode],capture_output=True,text=True,check=True,
                    cwd=source,env={**os.environ,"PYTHONPATH":str(installed),"OMP_THREAD_LIMIT":"1","OPENBLAS_NUM_THREADS":"1"})
   rows.append({"file":name,"mode":mode,"repetition":rep,**json.loads(p.stdout)})
summary={}
for name in dict.fromkeys(r["file"] for r in rows):
 summary[name]={m:{"median_seconds":statistics.median(r["seconds"] for r in rows if r["file"]==name and r["mode"]==m),
                    "max_rss_kib":max(r["peak_rss_kib"] for r in rows if r["file"]==name and r["mode"]==m)}
                for m in ("decoded","icc-srgb")}
out.write_text(json.dumps({"rows":rows,"summary":summary},indent=2)+"\n")
print(json.dumps(summary,indent=2))
