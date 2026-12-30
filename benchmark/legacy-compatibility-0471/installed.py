from pathlib import Path
import os,sys,json,hashlib,subprocess
P=Path(__file__).resolve().parent;F=json.loads((P/'api-freeze.json').read_text());ROOT=P/'inputs';modes=[('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]
sha=lambda b:hashlib.sha256(b).hexdigest();digest=lambda v:sha(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())
for path,expected in F['files'].items():assert sha((ROOT/path).read_bytes())==expected,path

def run(args,**kw):
 r=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=30,**kw)
 return r

def flags(name,opts,paths):
 if name=='compare_pixel_changes':
  f=['--compare-pixels-to',str(paths[1])]
  if 'channel_tolerance' in opts:f+=['--pixel-channel-tolerance',str(opts['channel_tolerance'])]
 elif name=='measure_color_connectivity':return ['--measure-color-connectivity',json.dumps(opts)]
 elif name=='measure_color_regions':f=['--measure-color',opts['color']]
 elif name=='measure_color_palette':f=['--measure-color-palette']
 elif name=='measure_color_regions_batch':return ['--measure-colors',json.dumps(opts['queries'])]
 elif name=='measure_color_runs':return ['--measure-color-runs',json.dumps(opts)]
 else:raise AssertionError(name)
 if 'crop' in opts:f+=['--crop',*map(str,opts['crop'])]
 return f

def mcp(exe,name,args,proto,strict):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':proto,'clientInfo':{'name':'legacy-compat-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
 req.append({'jsonrpc':'2.0','id':2,'method':'tools/list'} if name is None else {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':args}})
 req.append({'jsonrpc':'2.0','id':3,'method':'ping'})
 r=run([exe.parent/'blindsight-mcp'],input=''.join(json.dumps(x)+'\n' for x in req),env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':str(strict)})
 assert r.returncode==0,r.stderr;rows={x.get('id'):x for x in map(json.loads,r.stdout.splitlines())};assert rows[3]['result']=={},rows[3];v=rows[2]['result']
 if name is None:return v['tools']
 if v.get('isError'):return {'error':True,'message':v['content'][0]['text']}
 val=json.loads(v['content'][0]['text'])
 if proto=='2025-06-18':assert v['structuredContent']==val,v
 else:assert 'structuredContent' not in v
 return {'error':False,'value':val}

def five(exe,plan):
 name=plan['tool'];opts=plan['options'];paths=[ROOT/f for f in plan['files']]
 code='import blindsight,json,sys;print(json.dumps(getattr(blindsight,sys.argv[1])(*json.loads(sys.argv[2]),**json.loads(sys.argv[3]))))'
 r=run([exe,'-I','-c',code,name,json.dumps(list(map(str,paths))),json.dumps(opts)]);a={'error':True,'message':r.stderr.splitlines()[-1]} if r.returncode else {'error':False,'value':json.loads(r.stdout)}
 r=run([exe.parent/'blindsight',paths[0],*flags(name,opts,paths),'-f','json']);b={'error':True,'message':(r.stderr or r.stdout).splitlines()[-1]} if r.returncode else {'error':False,'value':json.loads(r.stdout)}
 args={'first':str(paths[0]),'second':str(paths[1])} if len(paths)==2 else {'source':str(paths[0])}
 args.update(opts,format='json');rows=[a,b,*[mcp(exe,name,args,p,s)for p,s in modes]]
 assert len({x['error']for x in rows})==1,(plan['id'],rows)
 if not a['error']:assert all(x['value']==a['value']for x in rows),plan['id']
 return rows

oldcur,oldleg,newcur,newleg=map(lambda x:Path(x).absolute(),sys.argv[1:5]);envs={'old_current':oldcur,'old_legacy':oldleg,'new_current':newcur,'new_legacy':newleg};receipts=[]
for plan in F['plans']:
 row={'id':plan['id'],'tool':plan['tool'],'environments':{}}
 for name,exe in envs.items():
  result=five(exe,plan);row['environments'][name]=result
  expected_error=(name=='old_legacy' and plan.get('old_legacy_error',False)) or (name=='old_current' and plan.get('old_current_error',False))
  assert result[0]['error']==expected_error,(plan['id'],name,result[0])
  if result[0]['error']:continue
  v=result[0]['value']
  if name=='old_legacy' and plan.get('legacy_wrong_geometry'):assert v['seeds']==plan['expected']['seeds'] and v['groups']!=plan['expected']['groups'];continue
  for k,val in plan['expected'].items():assert v[k]==val,(plan['id'],name,k,v[k],val)
 a=row['environments']['new_current'][0]['value'];b=row['environments']['new_legacy'][0]['value'];assert a==b,(plan['id'],'new current/legacy')
 for name in ('old_current','old_legacy'):
  old=row['environments'][name][0]
  if not old['error'] and not (name=='old_legacy' and plan.get('legacy_wrong_geometry')):assert old['value']==a,(plan['id'],name)
 receipts.append(row);print(plan['id'],'actual five interfaces ×4 stacks, expected differences only',flush=True)
 (P/'installed-results.json').write_text(json.dumps(receipts,indent=2,ensure_ascii=False)+'\n')
schemas=[]
for proto,strict in modes:
 s={n:mcp(exe,None,{},proto,strict)for n,exe in envs.items()};assert all(v==s['old_current']for v in s.values()) and len(s['old_current'])==18
 schemas.append({'protocol':proto,'strict':strict,'tools':18,'sha256':digest(s['old_current'])})
(P/'installed-tools.json').write_text(json.dumps(schemas,indent=2)+'\n');print('done',len(receipts),len(schemas))
