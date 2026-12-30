from pathlib import Path
import os,sys,json,time,hashlib
T=os.environ['BLINDSIGHT_COLOR_TARGET'];sys.path.insert(0,T)
import blindsight
P=Path(__file__).resolve().parent;ROOT=P.parent;c=next(x for x in json.loads((P/'frozen-cases.json').read_text())['cases'] if x['id']==sys.argv[1]);path=ROOT/c['source'];W,H=c['size'];x,y,X,Y=c['box'];box=[x/W,y/H,X/W,Y/H];assert hashlib.sha256(path.read_bytes()).hexdigest()==c['source_sha'];assert blindsight.__version__=='0.47.0' and Path(blindsight.__file__).resolve().is_relative_to(Path(T).resolve());
def rss():return {a.split(':')[0]:int(a.split()[1]) for a in Path('/proc/self/status').read_text().splitlines() if a.startswith(('VmHWM:','VmRSS:'))}
before=rss();start=time.perf_counter();inv=blindsight.measure_color_palette(path,crop=box);colors=[v['color'] for v in inv['colors'][:3]];batch=blindsight.measure_color_regions_batch(path,[{'color':k,'crop':box} for k in colors]);elapsed=(time.perf_counter()-start)*1000;after=rss();digest=hashlib.sha256(json.dumps([inv,batch],sort_keys=True,separators=(',',':')).encode()).hexdigest();print(json.dumps({'id':c['id'],'before':before,'after':after,'wall_ms':elapsed,'colors':colors,'result_sha':digest}))
