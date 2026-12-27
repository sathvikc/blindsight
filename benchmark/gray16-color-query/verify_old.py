"""Older signed-I Pillow build actual installed transport parity on fixed requests."""
from pathlib import Path
import importlib.util,json,os,subprocess,sys
from blindsight.color_regions import render_color_regions
H=Path(__file__).resolve().parent;root,env,p10,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
spec=importlib.util.spec_from_file_location('wire',H.parent/'region-retention'/'verify.py');wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
oldenv=wire.env;wire.env=lambda target,strict=False:oldenv(target,strict)|{'PYTHONPATH':str(p10)}
M=json.loads((root/'frozen.json').read_text());R={r['id']:r for r in json.loads((root/'candidate10.json').read_text())['rows']};os.chdir(root)
calls=[];expected=[];texts=[]
for id in ('worn_brick_wall-0','rock_path-3','ramp-128','gray-icc-2','gray-alpha16.png-0'):
 c=next(r for r in M['cases'] if r['id']==id);r=R[id]['result'];flags=[c['file'],'--measure-color',c['color'],'--color-tolerance',c['tolerance'],'--color-min-pixels',c['min_pixels']]
 assert json.loads(wire.call_cli(env,[*flags,'-f','json']))==r
 assert wire.call_cli(env,[*flags,'-f','text']).rstrip('\n')==render_color_regions(r)
 calls.append(('measure_color_regions',{'source':c['file'],'color':c['color'],'tolerance':c['tolerance'],'min_pixels':c['min_pixels'],'format':'json'}));expected.append(r)
n=[('measure_color_regions',{'source':'key-gray16.png','color':'#ffffff','format':'json'})]
for rev,strict in [('2024-11-05',False),('2025-06-18',True)]:
 _,a,_=wire.session(env,calls+n,rev,strict);assert [wire.payload(x) for x in a[:-1]]==expected and a[-1]['isError']
out.write_text(json.dumps(dict(cli_exact=2*len(calls),mcp_exact=2*len(calls),mcp_key_refused=2),indent=2)+'\n')
