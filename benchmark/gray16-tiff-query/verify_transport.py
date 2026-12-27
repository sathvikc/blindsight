"""Real installed CLI/MCP replay of the trusted explicit conversion, not the rejected prototype."""
from pathlib import Path
import gzip,importlib.util,json,subprocess,sys
import blindsight
HERE=Path(__file__).resolve().parent
env,source,out=map(Path,sys.argv[1:])
assert Path(blindsight.__file__).resolve().is_relative_to(env)
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
frozen=json.loads(gzip.decompress((HERE/'frozen.json.gz').read_bytes()))
rows=[c for c in frozen['cases'] if c['file'] in ('sentinel.tif','sedona.tif','moon.tif') and c['id'].endswith(('-3','-4','-6'))]
pairs=[];expected=[];cli=[]
for c in rows:
    original=source/c['file']; proxy=original.with_suffix('.proxy.png')
    for p in (original,proxy):
        args=dict(source=str(p),color=c['color'],tolerance=c['tolerance'],min_pixels=c['min_pixels'],format='json')
        d=blindsight.measure_color_regions(p,c['color'],tolerance=c['tolerance'],min_pixels=c['min_pixels'])
        if p==original: assert d['status']=='abstain' and d['reason']=='unsupported_format'
        else: assert all(d.get(k)==v for k,v in c['truth'].items() if k!='mask_sha256')
        r=subprocess.run([str(env/'bin/blindsight'),str(p),'--measure-color',c['color'],'--color-tolerance',str(c['tolerance']),'--color-min-pixels',str(c['min_pixels']),'-f','json'],env=wire.env(env),capture_output=True,text=True,check=True,timeout=30)
        assert json.loads(r.stdout)==d
        pairs.append(('measure_color_regions',args));expected.append(d); cli.append(dict(id=c['id'],proxy=p==proxy,response=d))
protocols=[]
for proto,strict in (('2024-11-05',False),('2025-03-26',False),('2025-06-18',False),('2025-06-18',True)):
    _,replies,_=wire.session(env,pairs,proto,strict)
    assert [wire.payload(r) for r in replies]==expected
    if strict: assert all(r['structuredContent']==d for r,d in zip(replies,expected))
    protocols.append(dict(protocol=proto,strict=strict,exact=len(replies)))
out.write_text(json.dumps(dict(version=blindsight.__version__,cli=cli,mcp=protocols),indent=2)+'\n')
print('Python/CLI',len(cli),'MCP',sum(r['exact'] for r in protocols))
