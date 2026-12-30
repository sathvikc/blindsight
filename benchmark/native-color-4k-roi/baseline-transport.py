import json,subprocess,sys,os,hashlib
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P.parent;exe=Path(sys.argv[1]).absolute();c=next(q for q in json.loads((P/'frozen-cases.json').read_text())['cases'] if q['id']=='energy-chart');path=ROOT/c['source'];W,H=c['size'];x,y,X,Y=c['box'];crop=[x/W,y/H,X/W,Y/H];color=c['colors'][0];queries=[{'color':k,'crop':crop} for k in c['colors']];run={'color':color,'axis':'rows','positions':[y,(y+Y)//2,Y-1],'span':[x,X]};conn={'color':color,'points':[[x,y],[X-1,Y-1]]};plans=[('measure_color_regions',{'color':color,'crop':crop},['--measure-color',color,'--crop',*map(str,crop)]),('measure_color_palette',{'crop':crop},['--measure-color-palette','--crop',*map(str,crop)]),('measure_color_regions_batch',{'queries':queries},['--measure-colors',json.dumps(queries)]),('measure_color_runs',run,['--measure-color-runs',json.dumps(run)]),('measure_color_connectivity',conn,['--measure-color-connectivity',json.dumps(conn)])]
rows=[]
for tool,args,flags in plans:
 py=json.loads(subprocess.check_output([str(exe),'-I','-c','import blindsight,json,sys; print(json.dumps(getattr(blindsight,sys.argv[1])(sys.argv[2],**json.loads(sys.argv[3]))))',tool,str(path),json.dumps(args)],text=True));cli=json.loads(subprocess.check_output([str(exe.parent/'blindsight'),str(path),*flags,'-f','json'],text=True));assert py==cli
 for proto,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
  req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':proto,'clientInfo':{'name':'roi-baseline','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':tool,'arguments':{'source':str(path),'format':'json',**args}}}];r=[json.loads(x) for x in subprocess.check_output([str(exe.parent/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':str(strict)}).splitlines()][-1]['result'];assert not r['isError'];v=json.loads(r['content'][0]['text']);assert v==py;
  if proto=='2025-06-18':assert r['structuredContent']==v
  else:assert 'structuredContent' not in r
 rows.append({'tool':tool,'args':args,'response':py});print(tool,'exact current refusal',flush=True)
(P/'baseline-transports.json').write_text(json.dumps(rows,indent=2)+'\n')
