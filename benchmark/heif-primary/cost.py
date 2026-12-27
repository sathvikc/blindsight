"""Isolate actual local primary conversion and stats extraction time/RSS."""
import json,os,resource,subprocess,sys,tempfile,time
from pathlib import Path
from primary_proxy import convert
from blindsight import extract
import pillow_heif
if len(sys.argv)>1 and sys.argv[1]=='--child':
    source=Path(sys.argv[2]);mode=sys.argv[3]
    if mode=='direct':
        pillow_heif.register_heif_opener(thumbnails=False,depth_images=False,aux_images=False,decode_threads=1)
        t=time.perf_counter();d=extract(str(source),modules=['stats'])
        r={'seconds':time.perf_counter()-t,'rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    elif mode=='convert':
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'proxy.png';t=time.perf_counter();convert(source,p)
            r={'seconds':time.perf_counter()-t,'rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               'png_bytes':p.stat().st_size}
    elif mode=='proxy':
        t=time.perf_counter();d=extract(str(source),modules=['stats'])
        r={'seconds':time.perf_counter()-t,'rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    else:raise ValueError(mode)
    print(json.dumps(r));sys.exit(0)
root,out=map(Path,sys.argv[1:3]);results={}
with tempfile.TemporaryDirectory() as tmp:
    for name in ('sewing-threads.heic','flower-iphone11.heic'):
        p=root/name;proxy=Path(tmp)/(p.stem+'.png');convert(p,proxy)
        results[name]={}
        for mode in ('direct','convert','proxy'):
            chosen=proxy if mode=='proxy' else p
            results[name][mode]=[json.loads(subprocess.check_output(
                [sys.executable,__file__,'--child',str(chosen),mode],text=True)) for _ in range(3)]
out.write_text(json.dumps(results,indent=2)+'\n');print(results)
