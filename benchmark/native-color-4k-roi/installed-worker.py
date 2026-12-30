"""Unmodified installed 0.47/0.46.2 package targets; same interpreter/dependencies."""
from pathlib import Path
import sys,os,json,time,hashlib
T=os.environ['BLINDSIGHT_COLOR_TARGET'];sys.path.insert(0,T)
import blindsight
from PIL import Image
P=Path(__file__).resolve().parent;ROOT=P.parent;kind=sys.argv[1];id,job,variant=sys.argv[2:5];c=next(x for x in json.loads((P/('fragmentation-freeze.json' if kind=='fragment' else 'resource-freeze.json')).read_text())['cases'] if x['id']==id);src=ROOT/c['source'];assert Path(blindsight.__file__).resolve().is_relative_to(Path(T).resolve());assert blindsight.__version__=={'old':'0.46.2','new':'0.47.0'}[variant];h=hashlib.sha256()
with src.open('rb') as f:
 for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
assert h.hexdigest()==c['source_sha'];W,H=c['size'];boxes=[c['box']] if job!='batch' else [c['box'],c['box2']];cols=[c['colors'][0]] if job!='batch' else c['colors'][:2];nc=[[x/W,y/H,X/W,Y/H] for x,y,X,Y in boxes];queries=[{'color':k,'crop':v} for k,v in zip(cols,nc)]
def rss():return {a.split(':')[0]:int(a.split()[1]) for a in Path('/proc/self/status').read_text().splitlines() if a.startswith(('VmHWM:','VmRSS:'))}
before=rss();start=time.perf_counter()
if job=='palette':v=blindsight.measure_color_palette(src,crop=nc[0])
elif job=='region':v=blindsight.measure_color_regions(src,cols[0],crop=nc[0])
else:v=blindsight.measure_color_regions_batch(src,queries)
elapsed=(time.perf_counter()-start)*1000;after=rss();sha=hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest();r=v.get('results',[v]);
if variant=='old' and W*H>4_000_000:assert all(z['status']=='abstain' and z['reason']=='input_cap' for z in r)
else:assert all(z['status']!='abstain' for z in r)
print(json.dumps({'kind':kind,'id':id,'job':job,'variant':variant,'before':before,'after':after,'wall_ms':elapsed,'result_sha':sha,'status':[z['status'] for z in r],'region':[z.get('region') for z in r],'source_size':[W,H],'pillow':Image.__version__,'version':blindsight.__version__}))
