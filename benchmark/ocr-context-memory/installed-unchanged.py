"""Representative unchanged default/pairwise exports and MCP tool definitions."""
from pathlib import Path
import json,subprocess,sys,os,hashlib
import blindsight
P=Path(__file__).resolve().parent;root=P.parent
old=Path(sys.argv[1]).absolute();new=Path(sys.executable)
assert blindsight.__version__=='0.42.1'
def mcp(exe,name,args,protocol,strict):
 init={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'clientInfo':{'name':'review','version':'1'},'capabilities':{}}}
 req=[init,{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/list'}]
 if name:req.append({'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':name,'arguments':args}})
 rows=[json.loads(l)['result'] for l in subprocess.check_output([str(exe.parent/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))).splitlines()]
 if name:
  v=rows[-1];assert not v['isError'],v;r=json.loads(v['content'][0]['text'])
  if protocol=='2025-06-18':assert v['structuredContent']==r
  else:assert 'structuredContent' not in v
  return r
 return rows[1]['tools']
def norm(x):return json.loads(json.dumps(x,ensure_ascii=False).replace(str(root)+'/', ''))
def py(exe,mode,*args):
 scripts={
 'default':'import json,sys,blindsight; print(json.dumps(blindsight.extract(sys.argv[1]).to_json()))',
 'locate':'import json,sys,blindsight; print(json.dumps(blindsight.locate_image(*sys.argv[1:])))',
 'compare':'import json,sys,blindsight; print(json.dumps(blindsight.compare_images(*sys.argv[1:])))',
 'pixels':'import json,sys,blindsight; print(json.dumps(blindsight.compare_pixel_changes(*sys.argv[1:])))',
 'palette':'import json,sys,blindsight; print(json.dumps(blindsight.measure_color_palette(sys.argv[1])))'}
 return json.loads(subprocess.check_output([str(exe),'-I','-c',scripts[mode],*map(str,args)],text=True))
chart=root/'adoption-study/rasters/chart.png';ui=root/'adoption-study/rasters/ui-before.png';after=root/'adoption-study/rasters/ui-after.png';patch=root/'gray-context-study/ui-patch.png'
plans=[
 ('default',[chart],'describe_image',{'source':str(chart),'format':'json'},[]),
 ('locate',[patch,ui],'locate_image',{'query':str(patch),'reference':str(ui),'format':'json'},['--locate-in',str(ui)]),
 ('compare',[after,ui],'compare_images',{'query':str(after),'reference':str(ui),'format':'json'},['--compare-to',str(ui)]),
 ('pixels',[after,ui],'compare_pixel_changes',{'first':str(after),'second':str(ui),'format':'json'},['--compare-pixels-to',str(ui)]),
 ('palette',[chart],'measure_color_palette',{'source':str(chart),'format':'json'},['--measure-color-palette'])]
rows=[]
for mode,paths,tool,args,cli_extra in plans:
 a=py(old,mode,*paths);b=py(new,mode,*paths);assert a==b,mode
 r=json.loads(subprocess.check_output([str(new.parent/'blindsight'),str(paths[0]),'-f','json',*cli_extra],text=True));assert r==a,(mode,'CLI')
 for protocol,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
  assert mcp(new,tool,args,protocol,strict)==a,(mode,protocol,strict)
 rows.append({'mode':mode,'source_sha256':[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths],'exact_all_five':True,'result':norm(b)})
 print(mode,'five exact',flush=True)
for protocol,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
 a=mcp(old,None,{},protocol,strict);b=mcp(new,None,{},protocol,strict);assert a==b and len(a)==18
(P/'installed-unchanged-results.json').write_text(json.dumps({'all_18_tool_definitions_exact_three_protocols':True,'results':rows},indent=2)+'\n')
